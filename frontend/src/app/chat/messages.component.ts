import { ChangeDetectorRef, Component, ElementRef, OnInit, inject, output, viewChild } from '@angular/core';
import { BotMessage, Message, UserMessage } from './message';

@Component({
  selector: 'app-messages',
  templateUrl: './messages.component.html',
  styleUrls: ['./messages.component.scss'],
  standalone: false,
})
export class MessagesComponent implements OnInit {
  ref = inject(ChangeDetectorRef);

  afterChatHtmlElem = viewChild.required<ElementRef<HTMLElement>>('afterChat');

  sendingMessage?: UserMessage = undefined;

  onClickedSendMessage = output<{messagesComponent: MessagesComponent, event: Event, message: UserMessage}>();

  mensajesChat: Message[] = [
    {
      autor: "usuario",
      hora: new Date(),
      contenido: "hola",
    },
    {
      autor: "chatbot",
      hora: new Date(),
      contenido: "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat. Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum",
    },
    {
      autor: "usuario",
      hora: new Date(2026, 10, 10, 3, 3, 10),
      contenido: "chau",
    },
    {
      autor: "chatbot",
      hora: new Date(2026, 10, 10, 3, 3, 7),
      contenido: "<error>",
      error: {
        userMessage: {
          autor: "usuario",
          hora: new Date(2026, 10, 10, 3, 3, 10),
          contenido: "chau",
        },
      },
    },
  ]

  constructor() {}

  ngOnInit() {}

  isSendingMessage(): boolean {
    return this.sendingMessage != undefined
  }

  startedSendingMessage(message: UserMessage) {
    if(this.sendingMessage != null) {
      throw "internal error: in the middle of sending a message"
    }

    this.sendingMessage = message;

    this.mensajesChat = [...this.mensajesChat, message]

    this.ref.markForCheck();
    
    this.scrollToBottom();
  }

  receivedResponseInner(withSent: (_: UserMessage) => Message) {
    const sent = this.sendingMessage;
    
    if(sent == undefined) {
      throw "internal error: wasn't sending a message"
    }

    this.sendingMessage = undefined;

    this.mensajesChat = [
      ...this.mensajesChat,
      withSent(sent),
    ];

    // sin esto, tarda segundos en actualizar la pagina
    this.ref.markForCheck();

    this.scrollToBottom();
  }

  errorReceivedResponse(message: string): void {
    this.receivedResponseInner(sent => {
      return {
        autor: "chatbot",
        hora: new Date(),
        contenido: message,
        error: {
          userMessage: sent,
        },
      }
    });      
  }

  receivedResponse(message: BotMessage) {
    this.receivedResponseInner(_ => message);
  }

  scrollToBottom() { 
    const afterChatHtmlElem = this.afterChatHtmlElem();
    const options: ScrollIntoViewOptions = {behavior: 'instant', block: 'start', inline: undefined};
    setTimeout(() => afterChatHtmlElem.nativeElement.scrollIntoView(options), 200);
    setTimeout(() => afterChatHtmlElem.nativeElement.scrollIntoView(options), 500);
  }

  async resendMessage(event: Event, message: UserMessage) {
    this.onClickedSendMessage.emit({messagesComponent: this, event, message});
  }

  onClickedSendMessageHandler(event: Event, mensaje: Message) {
    this.onClickedSendMessage.emit({ 
      messagesComponent: this, 
      event, 
      message: {...mensaje.error!.userMessage, hora: new Date()},
    })
  }
}


