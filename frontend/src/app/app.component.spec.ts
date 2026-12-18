import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Title } from '@angular/platform-browser';
import { Router } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';

import { AppComponent } from './app.component';
import { AppModule } from './app.module';

describe('AppComponent', () => {

  beforeEach(async () => {
    localStorage.clear();
    await TestBed.configureTestingModule({
      imports: [AppModule],
      providers: [provideHttpClient(), provideHttpClientTesting()],
    }).compileComponents();
  });

  it('should create the app', () => {
    const fixture = TestBed.createComponent(AppComponent);
    const app = fixture.componentInstance;
    expect(app).toBeTruthy();
  });

  it('no muestra el botón flotante antes de la primera navegación', () => {
    const fixture = TestBed.createComponent(AppComponent);
    fixture.detectChanges();
    expect(fixture.componentInstance.showLauncher()).toBe(false);
  });

  it('muestra el botón flotante en la página de prueba y no en la pestaña propia; cada una con su título', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    const harness = await RouterTestingHarness.create();
    const title = TestBed.inject(Title);

    await harness.navigateByUrl('/');
    expect(fixture.componentInstance.showLauncher()).toBe(true);
    expect(title.getTitle()).toBe('Página de prueba · Facultad de Informática');

    await TestBed.inject(Router).navigateByUrl('/asistente');
    expect(fixture.componentInstance.showLauncher()).toBe(false);
    expect(title.getTitle()).toBe('Asistente virtual · Facultad de Informática');
  });

  it('ante una URL desconocida sigue mostrando el botón flotante', async () => {
    const fixture = TestBed.createComponent(AppComponent);
    await TestBed.inject(Router).navigateByUrl('/no-existe').catch(() => undefined);
    expect(fixture.componentInstance.showLauncher()).toBe(true);
  });
});
