import { Component, OnInit, input, output } from '@angular/core';

import { Autor, BotMessage, BotMessageError, Message, MessageType, UserMessage } from './message';

@Component({
  selector: 'app-message',
  templateUrl: './message.component.html',
  styleUrls: ['./message.component.scss'],
  standalone: false,
})
export class MessageComponent {
  autor = input<Autor>();
  hora = input<Date>(new Date());
  contenido = input<string>("");
  tipo = input<MessageType>("mensaje");
  onClickedSendMessage = output<Event>();


  clickedResend(event: Event) {
    this.onClickedSendMessage.emit(event);
  }

  horaFormateada() {
    const now: Date = new Date();
    const hora = this.hora();

    if(
      now.getMonth() == hora.getMonth() &&
      now.getDate() == hora.getDate() &&
      now.getFullYear() == hora.getFullYear()
    ) {
      return hora.toLocaleTimeString()
    } else {
      return hora.toLocaleString()
    }
  }
}