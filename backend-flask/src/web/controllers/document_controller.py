from flask import Blueprint, render_template, redirect, url_for, request, flash, current_app, session
from src.core.board.document import Document
from src.core.database import db
from src.web.controllers.auth_controller import login_required 
from src.utils.pdf_chunker import process_pdf_file
from src.utils.embeddings import EmbeddingService  
from src.utils.qdrant_service import QdrantService  
from src.utils.document_dedup import content_fingerprint, dedupe_hits, find_near_duplicate
import os
import hashlib
from sqlalchemy import func
from werkzeug.utils import secure_filename

UPLOAD_FOLDER = os.path.join(os.getcwd(), 'data')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx', 'txt', 'md'}

# Fragmentos que devuelve /document/api/search (el agente usa los primeros).
MAX_SEARCH_RESULTS = 5

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

MAX_TITLE_LENGTH = Document.__table__.c.title.type.length


def normalize_title(title):
    """Título sin espacios al principio, al final ni repetidos."""
    return " ".join((title or "").split())


def title_error(title):
    """Motivo por el que no se acepta un título ya normalizado, o None si es válido."""
    if not title:
        return "El título es obligatorio."
    if len(title) > MAX_TITLE_LENGTH:
        return f"El título no puede superar los {MAX_TITLE_LENGTH} caracteres."
    if not any(c.isalnum() for c in title):
        return "El título debe tener al menos una letra o un número."
    if db.session.query(Document).filter(func.lower(Document.title) == func.lower(title)).first():
        return f"El título '{title}' ya está en uso. Por favor elige otro."
    return None


class DuplicateContentError(Exception):
    """El contenido del PDF ya está indexado en otro documento."""

    def __init__(self, match):
        document_id, indexed_title = match
        super().__init__(f"contenido duplicado del documento {document_id}")
        self.document_id = document_id
        self.indexed_title = indexed_title


REPLACE_HINT = " Si es una versión nueva, elimina antes el documento anterior."


def duplicate_message(error, new_document_id):
    """Mensaje para el administrador cuando el contenido ya está indexado."""
    existing = None
    if error.document_id != new_document_id:
        existing = db.session.get(Document, error.document_id)
    # Tras reset-db, un documento nuevo puede tener el id de chunks viejos: se compara el título.
    if existing and (error.indexed_title is None or error.indexed_title == existing.title):
        return (f"El contenido de este archivo ya está cargado en el documento '{existing.title}'. "
                "No se permite cargar el mismo contenido dos veces." + REPLACE_HINT)
    title = f" como '{error.indexed_title}'" if error.indexed_title else ""
    return (f"El contenido de este archivo ya está indexado para el asistente{title}, aunque no figura "
            f"en el listado (document_id {error.document_id} en Qdrant). Pide que se elimine ese índice "
            "antes de volver a cargarlo (backend-flask/README.md).")


def calculate_file_hash(file_stream):
    """Calcula el hash SHA256 de un archivo para verificar duplicados por contenido."""
    sha256_hash = hashlib.sha256()
    for byte_block in iter(lambda: file_stream.read(4096), b""):
        sha256_hash.update(byte_block)
    file_stream.seek(0)
    return sha256_hash.hexdigest()

document_blueprint = Blueprint("document", __name__, url_prefix="/document")

@document_blueprint.get("/")
@login_required
def index():
    docs = db.session.query(Document).order_by(Document.uploaded_at.desc()).all()
    return render_template("document/index.html", documents=docs, active_page='documentos')

@document_blueprint.get("/create")
@login_required
def create():
    return render_template("document/create.html", active_page='documentos', max_title_length=MAX_TITLE_LENGTH)

@document_blueprint.post("/create")
@login_required
def create_post():
    # 1. Obtener datos
    title = normalize_title(request.form.get("title"))
    description = request.form.get("description")
    
    # Validaciones básicas
    if not description:
        flash("La descripción es obligatoria", "danger")
        return redirect(url_for("document.create"))

    error = title_error(title)
    if error:
        flash(error, "danger")
        return redirect(url_for("document.create"))

    if "file" not in request.files:
        flash("No se envió ningún archivo", "danger")
        return redirect(url_for("document.create"))
    
    file = request.files["file"]
    
    if file.filename == "":
        flash("Nombre de archivo vacío", "danger")
        return redirect(url_for("document.create"))

    # Validación: Extensión permitida
    if not allowed_file(file.filename):
        flash("Formato no válido. Solo se permiten archivos: PDF, Word, Texto (.txt) o Markdown (.md)", "danger")
        return redirect(url_for("document.create"))

    if file:
        # --- VALIDACIÓN: VERIFICAR DUPLICADO POR CONTENIDO (HASH) ---
        try:
            incoming_hash = calculate_file_hash(file)
            existing_docs = db.session.query(Document).all()
            
            for doc in existing_docs:
                if doc.file_path and os.path.exists(doc.file_path):
                    with open(doc.file_path, 'rb') as f_existing:
                        existing_hash = calculate_file_hash(f_existing)
                        
                        if incoming_hash == existing_hash:
                            flash(f"Este archivo ya existe en el sistema (Documento: '{doc.title}'). No se permite subir duplicados.", "warning")
                            return redirect(url_for("document.create"))
        except Exception as e:
            print(f"Error verificando duplicados: {e}")

        save_path = None
        try:
            # --- PASO 1: GUARDAR ARCHIVO FÍSICO ---
            filename = secure_filename(file.filename)
            save_path = os.path.join(UPLOAD_FOLDER, filename)
            
            if os.path.exists(save_path):
                base, ext = os.path.splitext(filename)
                import uuid
                filename = f"{base}_{uuid.uuid4().hex[:6]}{ext}"
                save_path = os.path.join(UPLOAD_FOLDER, filename)

            file.save(save_path)
            print(f"💾 Archivo guardado: {save_path}")

            # --- PASO 2: PREPARAR BASE DE DATOS (SIN COMMIT) ---
            new_doc = Document(
                title=title,
                description=description,
                file_path=save_path,
                uploaded_by=session["user_id"] 
            )
            db.session.add(new_doc)
            db.session.flush()
            print(f"📝 Documento preparado en BD (ID: {new_doc.id})")

            # --- PASO 3: PROCESAR PDF Y GENERAR EMBEDDINGS ---
            ext = filename.rsplit('.', 1)[1].lower()
            
            if ext == 'pdf':
                print(f"📄 Procesando PDF con chunking estructurado...")
                
                try:
                    # 3.1 Generar chunks por secciones
                    chunks = process_pdf_file(
                        save_path,
                        metadata={
                            'document_id': new_doc.id,
                            'title': title,
                            'description': description,
                            'uploaded_by': session["user_id"],
                            'filename': filename
                        }
                    )
                    print(f"✅ Generados {len(chunks)} chunks estructurados")

                    # 3.2 Contenido repetido: misma huella (antes de los embeddings, que son lo lento)
                    texts = [chunk['text'] for chunk in chunks]
                    fingerprint = content_fingerprint(texts)
                    for chunk in chunks:
                        chunk['metadata']['content_fingerprint'] = fingerprint
                    qdrant_service = QdrantService()
                    duplicate = qdrant_service.find_document_by_fingerprint(fingerprint)
                    if duplicate is not None:
                        raise DuplicateContentError(duplicate)

                    # 3.3 Generar embeddings
                    print(f"🔄 Generando embeddings...")
                    embedding_service = EmbeddingService()
                    embeddings = embedding_service.get_embeddings(texts, batch_size=10, role="document")
                    print(f"✅ Embeddings generados")

                    # 3.4 Contenido casi idéntico a un documento indexado sin huella
                    duplicate = find_near_duplicate(qdrant_service, chunks, embeddings)
                    if duplicate is not None:
                        raise DuplicateContentError(duplicate)

                    # 3.5 Insertar en Qdrant
                    print(f"📤 Insertando en Qdrant...")
                    success = qdrant_service.insert_chunks(chunks, embeddings, batch_size=100)
                    
                    if not success:
                        raise Exception("Error insertando chunks en Qdrant")
                    
                    # 3.6 Todo OK - commit
                    db.session.commit()
                    flash(f"✅ Documento procesado correctamente. Se generaron {len(chunks)} secciones.", "success")
                    print(f"🎉 Documento {new_doc.id} procesado completamente")
                    
                except DuplicateContentError as e:
                    message = duplicate_message(e, new_doc.id)
                    db.session.rollback()
                    if save_path and os.path.exists(save_path):
                        os.remove(save_path)
                    flash(message, "warning")
                    return redirect(url_for("document.create"))

                except Exception as e:
                    print(f"❌ Error procesando PDF: {e}")
                    import traceback
                    traceback.print_exc()
                    
                    # Rollback DB
                    db.session.rollback()
                    
                    # Limpiar archivo
                    if save_path and os.path.exists(save_path):
                        os.remove(save_path)
                        print("🧹 Archivo temporal eliminado")
                    
                    flash(f"Error procesando el documento: {str(e)}", "danger")
                    return redirect(url_for("document.create"))
            
            else:
                # Para otros formatos, por ahora solo guardar en BD
                db.session.commit()
                flash("Documento guardado. (Procesamiento de embeddings solo disponible para PDF)", "info")

            return redirect(url_for("document.index"))

        except Exception as e:
            db.session.rollback()
            print(f"❌ Error crítico: {e}")
            import traceback
            traceback.print_exc()
            
            if save_path and os.path.exists(save_path):
                try:
                    os.remove(save_path)
                except:
                    pass

            flash(f"Error creando documento: {str(e)}", "danger")
            return redirect(url_for("document.create"))

    return redirect(url_for("document.create"))


@document_blueprint.post("/delete/<int:id>")
@login_required
def delete(id):
    """Eliminar documento de BD y Qdrant"""
    doc = db.session.query(Document).get(id)
    
    if not doc:
        flash("El documento no existe.", "danger")
        return redirect(url_for("document.index"))

    try:
        print(f"🗑️ Eliminando documento {id}...")
        
        # 1. Eliminar de Qdrant primero
        qdrant_service = QdrantService()
        qdrant_success = qdrant_service.delete_by_document_id(doc.id)
        
        if not qdrant_success:
            print("⚠️ Error eliminando de Qdrant, pero continuando...")
        
        # 2. Eliminar archivo físico
        if doc.file_path and os.path.exists(doc.file_path):
            try:
                os.remove(doc.file_path)
                print(f"✅ Archivo físico eliminado: {doc.file_path}")
            except OSError as e:
                print(f"⚠️ No se pudo borrar archivo: {e}")
        
        # 3. Eliminar de BD
        db.session.delete(doc)
        db.session.commit()
        
        flash("Documento eliminado correctamente del sistema y de la IA.", "success")
        print(f"✅ Documento {id} eliminado completamente")
        
    except Exception as e:
        print(f"❌ Error eliminando documento: {e}")
        import traceback
        traceback.print_exc()
        db.session.rollback()
        flash("Error eliminando el documento. Intenta más tarde.", "danger")

    return redirect(url_for("document.index"))


@document_blueprint.get("/<int:id>/chunks")
@login_required
def view_chunks(id):
    """Ver los chunks/secciones de un documento procesado"""
    doc = db.session.query(Document).get(id)
    
    if not doc:
        flash("El documento no existe.", "danger")
        return redirect(url_for("document.index"))
    
    try:
        qdrant_service = QdrantService()
        chunks = qdrant_service.get_chunks_by_document(doc.id, limit=200)
        
        chunks_data = []
        for chunk in chunks:
            payload = chunk['payload']
            chunks_data.append({
                'section_title': payload.get('section_title', 'Sin título'),
                'section_hierarchy': payload.get('section_hierarchy', ''),
                'section_level': payload.get('section_level', 0),
                'chunk_length': payload.get('chunk_length', 0),
                'chunk_index': payload.get('chunk_index', 0),
                'text_preview': payload.get('text', '')[:200] + '...'
            })
        
        # Ordenar por chunk_index
        chunks_data.sort(key=lambda x: x['chunk_index'])
        
        return render_template(
            "document/chunks.html", 
            document=doc, 
            chunks=chunks_data,
            active_page='documentos'
        )
        
    except Exception as e:
        print(f"Error obteniendo chunks: {e}")
        import traceback
        traceback.print_exc()
        flash("No se pudieron cargar los chunks del documento.", "warning")
        return redirect(url_for("document.index"))
    
@document_blueprint.get("/api/list", strict_slashes=False)
def api_list_documents():
    """
    Endpoint para n8n: devuelve la lista de documentos en JSON
    Uso: GET /document/api/list
    Respuesta: {"documentos": [{"id": 1, "nombre": "...", "descripcion": "...", "created_at": "...", "filepath": "..."}]}
    """
    try:
        docs = db.session.query(Document).order_by(Document.uploaded_at.desc()).all()
        
        documentos = []
        for doc in docs:
            documentos.append({
                "id": doc.id,
                "nombre": doc.title,
                "descripcion": doc.description,
                "filepath": doc.file_path,
                "created_at": doc.uploaded_at.isoformat() if doc.uploaded_at else None,
                "uploaded_by": doc.uploaded_by,
                
            })
        
        return {
            "total": len(documentos),
            "documentos": documentos
        }, 200
        
    except Exception as e:
        print(f"Error en api_list_documents: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e)}, 500

@document_blueprint.post("/api/search", strict_slashes=False)
def api_search_chunks():
    import re
    try:
        data = request.get_json()
        query = data.get("query", "").strip()
        document_id = data.get("document_id")
        
        if not query:
            return {"error": "Query vacía"}, 400
        
        # 1. Generar embedding de la query
        embedding_service = EmbeddingService()
        query_embedding = embedding_service.get_embedding(query, role="query")
        
        # 2. Buscar en Qdrant
        qdrant_service = QdrantService()
        resultados_qdrant = qdrant_service.search_similar(
            query_vector=query_embedding,
            limit=20,
            document_id=document_id
        )

        # 3. Re-ranking por section_title y section_hierarchy
        def calcular_score_final(hit, query):
            score = hit['score']
            payload = hit['payload']

            def normalizar(texto):
                import unicodedata
                texto = texto.lower()
                return ''.join(
                    c for c in unicodedata.normalize('NFD', texto)
                    if unicodedata.category(c) != 'Mn'
                )

            query_norm = normalizar(query)
            section_title = normalizar(payload.get('section_title', ''))
            section_hierarchy = normalizar(payload.get('section_hierarchy', ''))

            palabras = [w for w in query_norm.split() if len(w) > 3]
            matches_title = sum(1 for w in palabras if w in section_title)
            matches_hierarchy = sum(1 for w in palabras if w in section_hierarchy)

            score += matches_title * 0.05
            score += matches_hierarchy * 0.02

            return score

        resultados_qdrant.sort(
            key=lambda h: calcular_score_final(h, query),
            reverse=True
        )

        # 4. Expandir chunks de secciones multi-parte
        expandidos = []
        secciones_expandidas = set()

        for hit in resultados_qdrant:
            section_title = hit['payload'].get('section_title', '')
            doc_id = hit['payload'].get('document_id')

            match = re.match(r'^(.+?)\s*\(parte \d+\)$', section_title)

            if match and doc_id:
                section_base = match.group(1).strip()
                clave = f"{doc_id}_{section_base}"

                if clave not in secciones_expandidas:
                    secciones_expandidas.add(clave)
                    hermanos = qdrant_service.get_chunks_by_section(section_base, doc_id)
                    expandidos.extend(hermanos)
            else:
                expandidos.append(hit)

        # 5. Deduplicar por chunk_index + document_id y por texto (el mismo contenido
        #    puede estar en dos documentos, o repetido dentro de uno)
        vistos_ids = set()
        resultados_final = []
        for hit in expandidos:
            uid = f"{hit['payload'].get('document_id')}_{hit['payload'].get('chunk_index')}"
            if uid not in vistos_ids:
                vistos_ids.add(uid)
                resultados_final.append(hit)

        # Siempre se limita: con la expansión de secciones llegaban más de 20 fragmentos, que
        # desbordaban el contexto del modelo (D-018).
        resultados_qdrant = dedupe_hits(resultados_final)[:MAX_SEARCH_RESULTS]

        # 6. Formatear respuesta
        resultados = []
        for hit in resultados_qdrant:
            payload = hit['payload']
            page_content = payload.get('pageContent', '')
            texto_preview = page_content[:1500] + "..." if len(page_content) > 1500 else page_content

            resultados.append({
                "score": round(calcular_score_final(hit, query), 3),
                "texto": texto_preview,
                "seccion": payload.get('section_title', 'Sin título'),
                "jerarquia": payload.get('section_hierarchy', ''),
                "document_id": payload.get('document_id'),
                "chunk_index": payload.get('chunk_index'),
                "archivo": payload.get('filename', 'Desconocido'),
                "titulo": payload.get('title') or payload.get('filename', '')
            })

        return {
            "query": query,
            "filtro_document_id": document_id,
            "total_resultados": len(resultados),
            "resultados": resultados
        }, 200

    except Exception as e:
        print(f"Error en api_search_chunks: {e}")
        import traceback
        traceback.print_exc()
        return {"error": str(e)}, 500