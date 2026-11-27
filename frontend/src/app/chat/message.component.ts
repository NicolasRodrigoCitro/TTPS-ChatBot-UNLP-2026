import { Component, OnInit, input, output } from '@angular/core';

import { BotMessage, BotMessageError, Message, MessageType, UserMessage } from './message';

@Component({
  selector: 'app-message',
  templateUrl: './message.component.html',
  styleUrls: ['./message.component.scss'],
  standalone: false,
})
export class MessageComponent {
    autor = input<string>();
    hora = input<string>("");
    contenido = input<string>("");
    tipo = input<MessageType>("mensaje");
    onClickedSendMessage = output<Event>();


    clickedResend(event: Event) {
      this.onClickedSendMessage.emit(event);
    }
}