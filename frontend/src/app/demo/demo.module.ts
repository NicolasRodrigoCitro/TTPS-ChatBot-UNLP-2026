import { NgModule } from '@angular/core';
import { RouterModule } from '@angular/router';
import { IonicModule } from '@ionic/angular/lazy';

import { DemoPage } from './demo.page';

@NgModule({
  imports: [IonicModule, RouterModule.forChild([{ path: '', component: DemoPage }])],
  declarations: [DemoPage],
})
export class DemoPageModule {}
