import {Component} from '@angular/core';
import { NgModule } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';

import { IonicModule } from '@ionic/angular/lazy';
import { IonToast } from '@ionic/angular';

import { ChatPageRoutingModule } from './chat-routing.module';

import { ChatPage } from './chat.page';

import { MessagesComponent } from './messages.component';
import { MessageComponent } from './message.component';
import { FaqsComponent } from './faqs.component';

@NgModule({
  imports: [
    CommonModule,
    FormsModule,
    IonicModule,
    ChatPageRoutingModule,
  ],
  declarations: [ChatPage, FaqsComponent, MessageComponent, MessagesComponent]
})
export class ChatPageModule {}
