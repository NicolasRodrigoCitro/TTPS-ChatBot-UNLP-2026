import { NgModule } from '@angular/core';
import { PreloadAllModules, RouterModule, Routes } from '@angular/router';

const routes: Routes = [
  {
    // Página de prueba del botón flotante (US #10 regla 7). El asistente está en AppComponent.
    path: '',
    loadChildren: () => import('./demo/demo.module').then((m) => m.DemoPageModule),
    title: 'Página de prueba · Facultad de Informática',
  },
  {
    // El chat en su pestaña propia (US #10 esc. 4), sin el botón flotante (D-012).
    path: 'asistente',
    loadChildren: () => import('./assistant/assistant.module').then((m) => m.AssistantPageModule),
    title: 'Asistente virtual · Facultad de Informática',
    data: { assistantLauncher: false },
  },
];
@NgModule({
  imports: [
    RouterModule.forRoot(routes, { preloadingStrategy: PreloadAllModules })
  ],
  exports: [RouterModule]
})
export class AppRoutingModule {}
