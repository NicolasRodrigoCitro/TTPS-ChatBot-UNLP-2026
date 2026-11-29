from flask import render_template, redirect, url_for, jsonify, request, flash, current_app, session
from flask import Flask

import time


app = Flask(__name__)


preguntas_frecuentes = {
    1: {
        'pregunta': '¿Cuándo y dónde son las clases de consulta?',
        'respuesta': 'Las clases de consulta son mañana en aula 25 a las 18:00',
    },
    2: {
        'pregunta': '¿Cómo me inscribo a una mesa de examen final?',
        'respuesta': 'Ingresando a guarani-informatica, en la pestaña de examenes finales',
    },
    4: {
        'pregunta': '¿Dónde veo la cartelera de una materia?',
        'respuesta': 'Se encuentran en la Cartelera Virtual de la materia',
    },
    8: {
        'pregunta': '¿Qué horarios tiene Alumnos?',
        'respuesta': 'De 8:00 a 27:11',
    },
    16: {
        'pregunta': '¿Cómo solicito la constancia de alumno regular?',
        'respuesta': 'Ingresando a guarani-informatica, en la pestaña de tramites, con el item de Solicitar Constancias y Certificados',
    },
    32: {
        'pregunta': '¿Cuándo abre la inscripción a cursadas?',
        'respuesta': 'Abrió ayes y cierra en una semana',
    }
};


@app.get('/api/v1/list-faqs')
def listar_faqs():
    listado = [
        { 'id': id, 'pregunta': pr['pregunta'] }
        for id, pr
        in preguntas_frecuentes.items()
    ]

    return jsonify(listado)


@app.post('/api/v1/ask-faq')
def responder_pregunta_frecuente():
    try:
        data = request.get_json(force=True)
        idFaq = data["id"]
        response = preguntas_frecuentes[idFaq]['respuesta']
    except Exception as e:
        print(f"❌ Error en API de preguntas frecuentes: {e}")
        return jsonify({"error": str(e)}), 500

    return jsonify({"response": response})



@app.post('/api/v1/chat')
def chat():
    try:
        data = request.get_json(force=True)
        user_message = data.get("message", "")
    except Exception as e:
        print(f"❌ Error en API Chat: {e}")
        return jsonify({"error": str(e)}), 500

    if user_message.startswith("delay"):
        time.sleep(10)

    response = f"usted dijo: {user_message}"

    return jsonify({"response": response})

@app.after_request
def add_header(response):
    response.headers['Access-Control-Allow-Origin'] = '*'
    response.headers['Access-Control-Allow-Headers'] = 'content-type'
    return response

# Esto permite correrlo con "python app.py"
app.run(host="0.0.0.0", port=5000, debug=True)