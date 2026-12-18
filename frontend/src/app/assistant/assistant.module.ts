import { NgModule } from '@angular/core';
import { RouterModule } from '@angular/router';

import { ChatModule } from '../chat/chat.module';
import { AssistantPage } from './assistant.page';

@NgModule({
  imports: [ChatModule, RouterModule.forChild([{ path: '', component: AssistantPage }])],
  declarations: [AssistantPage],
})
export class AssistantPageModule {}
