import { ChangeDetectorRef, Component, OnInit, booleanAttribute, input, inject, output } from '@angular/core';

import { FaqData } from './faq-data';

import { FaqId, Faq, UserMessage } from './message'



@Component({
  selector: 'app-faqs',
  templateUrl: './faqs.component.html',
  styleUrls: ['./faqs.component.scss'],
  standalone: false,
})
export class FaqsComponent  implements OnInit {
  ref = inject(ChangeDetectorRef);

  data = inject(FaqData);

  onClickedQuestion = output<{ event: Event, message: UserMessage }>();

  onClickedVerTodas = output<void>();

  isModal = input(false, {transform: booleanAttribute});

  onClickedCerrar = output<void>();

  constructor() { }

  ngOnInit() {}

  initialize(preg: Faq[]) {
    this.data.initialize(preg);

    this.ref.markForCheck();
  }

  initializationFailed() {
    this.data.initializationFailed();
    
    this.ref.markForCheck();
  }

  clickedQuestionButton(event: Event, pregunta: Faq) {
    this.onClickedQuestion.emit({
      event: event,
      message: {
        autor: 'usuario',
        hora: new Date(),
        contenido: pregunta.pregunta,
        faqId: pregunta.id,
      },
    });
  }
}
