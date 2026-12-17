import { CommonModule } from '@angular/common';
import { NgModule } from '@angular/core';
import { IonicModule } from '@ionic/angular/lazy';

import { ChatPageRoutingModule } from './chat-routing.module';
import { ChatPage } from './chat.page';
import { MessageComponent } from './message.component';

@NgModule({
  imports: [CommonModule, IonicModule, ChatPageRoutingModule],
  declarations: [ChatPage, MessageComponent],
})
export class ChatPageModule {}
