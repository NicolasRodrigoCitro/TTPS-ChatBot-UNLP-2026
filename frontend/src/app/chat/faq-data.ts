import { Service } from '@angular/core';

import { FaqId, Faq, UserMessage } from './message'

@Service()
export class FaqData {
  private _preguntas: undefined | Faq[] = undefined;
  private _errorDeInit: boolean = false;

  initialize(preguntas: Faq[]): void {
    this._preguntas = preguntas;
  }
  initializationFailed() {
    this._errorDeInit = true;
  }

  preguntas(): undefined | Faq[] {
    return this._preguntas;
  }
  errorDeInit(): boolean {
    return this._errorDeInit;
  }
}
