import { HttpClient, HttpParams, HttpParameterCodec,} from '@angular/common/http';
import { ChangeDetectorRef, Component, ElementRef, inject, viewChild } from '@angular/core';

import { MessageHttpResponse } from '../tipos_http';
import { BotMessage, Message, UserMessage } from './message';
import { MessagesComponent } from './messages.component';

@Component({
  selector: 'app-chat',
  templateUrl: './chat.page.html',
  styleUrls: ['./chat.page.scss'],
  standalone: false,
})
export class ChatPage {
  ref = inject(ChangeDetectorRef);
  
  http = inject(HttpClient);

  mensajesChat = viewChild.required<MessagesComponent>('appMessages');

  entradaUsuario = ""

  constructor() {}

  async sendFullMessage(
    {messagesComponent: mensajesChat, event, message}: 
      {messagesComponent: MessagesComponent, event: Event, message: UserMessage},
  ) {
    const timeout = 3000;

    mensajesChat.startedSendingMessage(message);

    this.http
      .post<MessageHttpResponse>("http://localhost:5000/api/v1/chat", 
        { message: message.contenido },
        { timeout },
      )
      .subscribe({
        next: (data) => {
          mensajesChat.receivedResponse({
            autor: "chatbot",
            hora: new Date(),
            contenido: data.response,
            error: undefined,
          });
        },
        error: (err) => {
          let msg;

          if(err.status == 0) {
            msg = (err.error.name == "TimeoutError")
              ? "No pudimos procesar tu consulta en este momento"
              : "Servicio de la facultad fuera de servicio, No pudimos procesar tu consulta en este momento, haga otra consulta o intenteló mas tarde..";
          } else if(err.status == 500) {
            msg = "error interno del servidor";
          } else {
            msg = "error desconocido";
          }

          mensajesChat.errorReceivedResponse(msg);

          // sin esto, tarda segundos en actualizar la pagina
          this.ref.markForCheck();
        },
      });
  }

  async onSubmitMensaje(event: Event) {
    const copiaEntradaUsuario = this.entradaUsuario;
    this.entradaUsuario = "";

    this.sendFullMessage({
      messagesComponent: this.mensajesChat(),
      event, 
      message: {
        autor: "usuario",
        hora: new Date(),
        contenido: copiaEntradaUsuario,
      }
    });
  }

}
