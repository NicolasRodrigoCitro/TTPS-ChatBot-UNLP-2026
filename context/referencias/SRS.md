  
---

# Especificación de Requisitos del Software (SRS) 

**Proyecto:** Asistente conversacional con IA para la Facultad de Informática (UNLP)  
**Identificación:** Grupo 1

---
# **1\. Introducción** 

### **1.1 Propósito y Alcance** 

El propósito de este documento es definir la Especificación de Requisitos de Software (SRS) de acuerdo a lo discutido y acordado entre el equipo de desarrollo y el representante de la Facultad de Informática de la UNLP, para el desarrollo del Producto Mínimo Viable (MVP) de un Asistente Conversacional con Inteligencia Artificial y un backend de administración.

### **1.2 Definiciones, Acrónimos y Abreviaturas** 

**SRS:** Especificación de Requisitos de Software (*Software Requirements Specification*).

**EMBEDDING (Vector Embedding):** proceso de conversión de un texto, imagen o documento a una secuencia de números (un vector) que representa su significado o concepto. Esto permite que el sistema realice búsquedas semánticas optimizadas por proximidad vectorial: entiende que la pregunta *"¿dónde rindo?"* es parecido en significado por cercanía a *"aulas asignadas para finales"*, aunque utilicen palabras completamente distintas.

**LLM:** Modelo de Lenguaje de Gran Escala (*Large Language Model*). Modelo de aprendizaje profundo entrenado con grandes volúmenes de texto para procesar, razonar y generar lenguaje natural en función de un contexto de entrada. 

**API:** Interfaz de Programación de Aplicaciones (*Application Programming Interface*). Conjunto de reglas o protocolos que permiten que las aplicaciones de software se comuniquen entre sí para intercambiar datos, características y funcionalidades. 

**MVP:** Producto Mínimo Viable (*Minimum Viable Product*). Es la versión más básica y funcional de un producto que cuenta solo con las características esenciales para resolver el problema principal del usuario.

**Prompt Injection:** Técnica de manipulación de entrada para eludir los límites de seguridad de un LLM.

# **2\. Descripción General** 

La Facultad de Informática de la UNLP cuenta con un sistema de un asistente conversacional que emplea inteligencia artificial para responder diferentes consultas en lenguaje natural mediante WhatsApp. Este proyecto consiste en la extensión y revisión de este sistema, con el objetivo de preparar su integración a la aplicación móvil de la Facultad de Informática. El sistema cuenta con un sistema de administración que se deberá extender para tener seguimiento y control sobre las conversaciones que procese.

La solución actual se basa en modelos de lenguaje propietarios y este nuevo desarrollo busca explorar soluciones de código abierto e independientes que puedan estar alojadas en los servidores de la Facultad de Informática.  Esto es un requerimiento deseable que depende de contar con los recursos de hardware necesarios, en caso contrario se continuará con el desarrollo con los modelos que son utilizados actualmente.

### **2.1 Funciones a desarrollar**

El software deberá operar como **asistente conversacional** que resuelva consultas de índole académica e institucional sobre la Facultad. La interacción con este asistente será a través de una nueva aplicación web que deberá ser desarrollada empleando las mismas tecnologías que la aplicación móvil que tiene la Facultad de Informática, a fin de facilitar su posterior integración.

El sistema actual cuenta con un backoffice de gestión que se desea extender para cubrir las siguientes funcionalidades:

- Almacenar las conversaciones  
- Ver las conversaciones para evaluar su uso y funcionamiento general del sistema.

### **2.3 Usuarios**

El sistema contempla dos tipos de usuarios diferenciados por objetivos y nivel de interacción con la plataforma: 

| Tipo Usuario | Descripción | Objetivos | Funcionalidades |
| :---- | :---- | :---- | :---- |
| Estudiante | Usuario de la interfaz de chat | Resolver consultas académicas relacionadas con la Facultad | 1\. Iniciar conversación 2\. Realizar consulta |
| Administrador | Usuario del sistema backoffice. | Monitorear el funcionamiento del sistema, comportamiento y respuestas del agente. | 1\. Ver listado de conversaciones 2\. Acceder a una conversación 3\. Marcar como favorito 4\. Filtrar conversaciones |

### **2.4 Restricciones generales**

* **Interfaces y ecosistema preexistente:** El frontend debe desarrollarse con las tecnologías de Ionic 7 y Angular \+14 para integrarse en el futuro con la aplicación móvil de la Facultad de Informática. Esta interfaz se presentará como una aplicación web para usar de modelo.  
* **Limitaciones de infraestructura:**   
  La posibilidad de desplegar servicios de inferencia LLM y embedding en servidores provistos por la Facultad está condicionada por los recursos de cómputo y memoria del hardware que se pueda proveer, ya que éstos pueden limitar enormemente la calidad y viabilidad del servicio.   
* **Seguridad:**   
  El sistema no debe almacenar datos personales ni requerir el registro de los estudiantes para su uso.

### **2.5 Supuestos y dependencias**

**Dependencias:** 

* **Disponibilidad de la API de Gestión Docente:** El sistema depende del funcionamiento continuo, la estabilidad operativa y la conectividad de red de los *endpoints* provistos por el Sistema de Gestión Docente. Cualquier modificación en las rutas, parámetros de entrada o esquemas de respuesta JSON de dicha API requerirá ajustes en la capa de integración del backend.    
* **Infraestructura de hardware y alojamiento:** El despliegue de los servicios backend y la viabilidad de ejecutar un modelo de lenguaje en forma local dependen de los recursos de cómputo, memoria RAM, VRAM y conectividad que la Facultad de Informática asigne en sus servidores o máquinas virtuales.  
* **Conectividad a Internet:** La operación global del sistema depende de una conexión a Internet activa y continua, tanto por parte de los servidores donde se alojen el backend y la base vectorial, como en los dispositivos de los usuarios que consumen la aplicación. 

# **3\. Requerimientos**

Esta sección detalla los requerimientos funcionales y no funcionales que condicionan el comportamiento, alcance y desarrollo del sistema.

## **3.1. Requerimientos Funcionales** 

### **Módulo: Interfaz de Chat**

#### **RF 00 — Envío y Recepción de Mensajes**

**Descripción:** El sistema debe permitir conversar con el chatbot. El usuario debe poder escribir una consulta para el chatbot, enviar el mensaje, y recibir una respuesta del chatbot.

#### **RF 01 — Persistencia de la Conversación en el dispositivo**

**Descripción:** El sistema debe guardar en el dispositivo del usuario un ID de sesión asociado a la conversación en curso para poder recuperar su contenido en otro momento. Al abrir la interfaz de chat, si existe una conversación en curso asociada al dispositivo del usuario, el sistema deberá mostrarla para que pueda continuarla.

#### **RF 02 — Visualización de la conversación**

**Descripción:** El sistema debe mostrar la conversación con el chatbot, ordenando las consultas y respuestas de manera cronológica para permitir el seguimiento del contexto conversacional. 

#### **RF 03 — Indicador de procesamiento**

**Descripción:** Durante el tiempo de espera entre el envío de un mensaje y hasta recibir la respuesta, la interfaz del chat debe mostrar un indicador visual de que la solicitud está siendo procesada e inhibir el envío de mensajes del usuario hasta que se retorne la respuesta.

#### **RF 04 — Iniciar nueva conversación**

**Descripción:** El sistema debe permitir al usuario iniciar una nueva conversación. Al hacerlo, la interfaz mostrará un diálogo vacío y los mensajes siguientes se asociarán a una nueva conversación.

#### **RF 05 — Eliminar sesion activa**

**Descripción:** El sistema debe poder eliminar la sesión activa para permitir al usuario iniciar una nueva conversación.

#### **RF 06 — Manejo de Fallos y Tiempos de Espera (Timeouts)**

**Descripción:** En caso de fallos de red, caídas de las APIs o si el tiempo de respuesta del modelo sobrepasa un límite tolerable (*timeout*), el sistema debe detener la espera y presentar un mensaje de error amigable al usuario (ej. *"No pudimos procesar tu consulta en este momento. Por favor, intente nuevamente más tarde"*), evitando la interrupción del funcionamiento de la interfaz.

### **Módulo: Backoffice (Interfaz de Administración)**

#### **RF 07 — Registro de Interacciones**

**Descripción:** El sistema debe almacenar cada conversación iniciada por los usuarios, registrando:

- ID único de conversación  
- Título (generado a partir de los primeros 50 caracteres)  
- Mensajes  
  - Autor (Usuario o Bot)  
  - Contenido  
  - Fecha y hora  
- Fecha de última interacción

#### **RF 08 — Listado de conversación**

**Descripción:** El sistema debe listar las conversaciones registradas y proporcionar opciones de filtrado por título, favorito, rango de fecha (desde y hasta) de la última interacción. El listado deberá estar paginado con un máximo de 20 conversaciones por página, ordenado por Fecha de última interacción descendente. Cada conversación puede marcarse o desmarcarse como favorita. El listado debe mostrar: 

- Título  
- Fecha de última interacción  
- Si está marcada como favorita

#### **RF 09 — Acceso a conversación**

**Descripción:** El sistema debe permitir acceder a una conversación registrada, y ver en detalle todos sus mensajes, ordenados cronológicamente por fecha y hora, distinguiendo aquellos generados por el bot y los del usuario. El administrador debe poder marcar o desmarcar una conversación como favorita.

#### **RF 10 — Marcado de favorito**

**Descripción:** El sistema debe permitir al administrador marcar como favorita una conversación.

#### **RF 11 — Desmarcado de favorito**

**Descripción:** El sistema debe permitir al administrador desmarcar como favorita una conversación.

## **3.2. Requerimientos No Funcionales**

### **Interfaz de Hardware**

#### **RNF 00 — Compatibilidad con Infraestructura Institucional**

**Descripción:** El backend y los servicios de soporte deben ser compatibles para su despliegue y ejecución en servidores o máquinas virtuales provistos por la Facultad de Informática.

### **Restricciones de diseño**

#### **RNF 01 — Restricción de Interfaz Web**

**Descripción:** El canal de interacción con el chatbot debe estar restringido a una interfaz web (widget o ventana modal responsiva), integrada dentro de la plataforma institucional y accesible desde navegadores web móviles y de escritorio.

### **Seguridad y Robustez**

#### **RNF 02 — Mitigación de Inyecciones y Seguridad Contextual**

**Descripción:** El sistema debe mitigar ataques de *Prompt Injection* e ignorar peticiones ajenas al ámbito de la facultad.

#### **RNF 03 — Gestión Desacoplada de Credenciales**

**Descripción:** El sistema debe gestionar todas las claves de acceso a APIs, tokens de autenticación y endpoints mediante variables de entorno, prohibiendo su inclusión explícita (*hardcoding*) en el código fuente.

### **Mantenibilidad y Portabilidad**

#### **RNF 04 — Modularidad del Proveedor de Inferencia**

**Descripción:** El sistema debe permitir la transición entre modelos locales y APIs externas sin requerir modificaciones en el código fuente.

### **Usabilidad y Privacidad**

#### **RNF 05 — Acceso Anónimo**

**Descripción:** Los estudiantes deben poder utilizar el chatbot de manera libre y anónima.

