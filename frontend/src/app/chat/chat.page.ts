import { HttpClient, HttpParams, HttpParameterCodec,} from '@angular/common/http';
import { ChangeDetectorRef, Component, ElementRef, inject, viewChild } from '@angular/core';

import { MessageHttpResponse } from '../tipos_http';
import { BotMessage, Message, UserMessage } from './message';
import { MessagesComponent } from './messages.component';
import { AlertService } from './alert-service';

@Component({
  selector: 'app-chat',
  templateUrl: './chat.page.html',
  styleUrls: ['./chat.page.scss'],
  standalone: false,
})
export class ChatPage {
  ref = inject(ChangeDetectorRef);
  
  http = inject(HttpClient);

  alertSrv = new AlertService();
  
  mensajesChat = viewChild.required<MessagesComponent>('appMessages');

  entradaUsuario = ""

  constructor() {}

  ngOnInit() {
    this.mensajesChat().initialize((event: Event, msg: UserMessage) => {
      this.sendFullMessage(event, msg)
    })
  }

  async sendFullMessage(event: Event, message: UserMessage) {
    const timeout = 3000;

    const mensajesChat = this.mensajesChat();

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

    this.sendFullMessage(event, {
      autor: "usuario",
      hora: new Date(),
      contenido: copiaEntradaUsuario,
    });
  }

}
