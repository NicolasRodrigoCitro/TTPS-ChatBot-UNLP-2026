import { ChangeDetectorRef, Component, OnInit, inject, output } from '@angular/core';

import { FaqId, Faq, UserMessage } from './message'



@Component({
  selector: 'app-faqs',
  templateUrl: './faqs.component.html',
  styleUrls: ['./faqs.component.scss'],
  standalone: false,
})
export class FaqsComponent  implements OnInit {
  ref = inject(ChangeDetectorRef);

  preguntas: undefined | Faq[] = undefined;

  errorDeInit: boolean = false;

  onClickedQuestion = output<{ event: Event, message: UserMessage }>();

  constructor() { }

  ngOnInit() {}

  initialize(preg: Faq[]) {
    this.preguntas = preg;

    this.ref.markForCheck();
  }

  initializationFailed() {
    this.errorDeInit = true;
    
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
