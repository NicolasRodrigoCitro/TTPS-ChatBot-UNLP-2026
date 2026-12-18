import { Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRouteSnapshot, NavigationCancel, NavigationEnd, NavigationError, Router } from '@angular/router';
import { filter } from 'rxjs';

@Component({
  selector: 'app-root',
  templateUrl: 'app.component.html',
  styleUrls: ['app.component.scss'],
  standalone: false,
})
export class AppComponent {
  private readonly router = inject(Router);
  /**
   * El botón flotante, salvo en las rutas con `data.assistantLauncher: false` (la pestaña propia).
   * No se crea hasta la primera navegación, para que no aparezca un instante al cargar esas rutas.
   */
  readonly showLauncher = signal(false);

  constructor() {
    this.router.events
      .pipe(
        // También ante un error o una cancelación (URL desconocida): el botón no debe desaparecer.
        filter((event) => event instanceof NavigationEnd || event instanceof NavigationError || event instanceof NavigationCancel),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.showLauncher.set(!hidesLauncher(this.router.routerState.snapshot.root)));
  }
}

function hidesLauncher(route: ActivatedRouteSnapshot): boolean {
  return route.data['assistantLauncher'] === false || (route.firstChild !== null && hidesLauncher(route.firstChild));
}
