import { HttpClient, HttpParams, HttpParameterCodec,} from '@angular/common/http';
import { ChangeDetectorRef, Component, ElementRef, inject, viewChild } from '@angular/core';
import { IonModal } from '@ionic/angular';


import { MessageHttpResponse } from '../tipos_http';
import { BotMessage, Faq, Message, UserMessage } from './message';
import { MessagesComponent } from './messages.component';
import { FaqsComponent } from './faqs.component';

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

  faqs = viewChild.required<FaqsComponent>('faqsComponent');

  modalForFaq = viewChild.required<IonModal>('modalForFaq');

  faqsModal = viewChild.required<FaqsComponent>('faqsComponentInModal');

  entradaUsuario = ""

  constructor() {
    this.http
      .get<Faq[]>("http://localhost:5000/api/v1/list-faqs", { timeout: 5000 })
      .subscribe({
        next: (data) => {
          this.faqs().initialize(data);
        },
        error: (_err) => {
          this.faqs().initializationFailed();
        },
      })
  }

  async sendFullMessage({event, message}: { event: Event, message: UserMessage }) {
    const timeout = 3000;
    const mensajesChat = this.mensajesChat();

    this.closeFaqModal();

    mensajesChat.startedSendingMessage(message);

    let consulta;
    if(message.faqId == undefined) {
      consulta = this.http
        .post<MessageHttpResponse>("http://localhost:5000/api/v1/chat", 
          { message: message.contenido },
          { timeout },
        )
    } else {
      consulta = this.http
        .post<MessageHttpResponse>("http://localhost:5000/api/v1/ask-faq", 
          { id: message.faqId },
          { timeout },
        );
    }

    consulta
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
      event, 
      message: {
        autor: "usuario",
        hora: new Date(),
        contenido: copiaEntradaUsuario,
      }
    });
  }

  closeFaqModal() {
    this.modalForFaq().dismiss();
  }

}
