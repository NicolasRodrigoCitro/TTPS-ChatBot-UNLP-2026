import { NgModule } from '@angular/core';
import { PreloadAllModules, RouterModule, Routes } from '@angular/router';

const routes: Routes = [
  {
    // Página de prueba del botón flotante (US #10 regla 7). El asistente está en AppComponent.
    path: '',
    loadChildren: () => import('./demo/demo.module').then((m) => m.DemoPageModule),
  },
];
@NgModule({
  imports: [
    RouterModule.forRoot(routes, { preloadingStrategy: PreloadAllModules })
  ],
  exports: [RouterModule]
})
export class AppRoutingModule {}
