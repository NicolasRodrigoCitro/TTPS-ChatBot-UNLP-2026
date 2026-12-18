import { CommonModule } from '@angular/common';
import { NgModule } from '@angular/core';
import { IonicModule } from '@ionic/angular/lazy';

import { AssistantLauncherComponent } from './assistant-launcher.component';
import { ChatPage } from './chat.page';
import { MessageComponent } from './message.component';

/** El asistente: botón flotante, widget y vista del chat (specs/frontend-chat.md). */
@NgModule({
  imports: [CommonModule, IonicModule],
  declarations: [AssistantLauncherComponent, ChatPage, MessageComponent],
  exports: [AssistantLauncherComponent, ChatPage],
})
export class ChatModule {}
