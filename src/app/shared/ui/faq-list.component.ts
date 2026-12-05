import { ChangeDetectionStrategy, Component, input } from '@angular/core';
import { Faq } from '../models/faq.model';

@Component({
  selector: 'app-faq-list',
  changeDetection: ChangeDetectionStrategy.OnPush,
  templateUrl: './faq-list.component.html',
  styleUrl: './faq-list.component.css',
})
export class FaqListComponent {
  readonly faqs = input.required<readonly Faq[]>();
}
