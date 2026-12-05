import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { BenefitBlock, TextRun } from './service.model';

@Component({
  selector: 'app-benefit-list',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './benefit-list.component.html',
  styles: `
    :host {
      display: block;
      padding: 1%;
    }
  `,
})
export class BenefitListComponent {
  readonly blocks = input.required<readonly BenefitBlock[]>();

  protected isText(run: TextRun): run is string {
    return typeof run === 'string';
  }
}
