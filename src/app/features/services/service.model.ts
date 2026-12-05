import { Faq } from '../../shared/models/faq.model';

/** A run of text; `{ strong }` runs are highlighted. */
export type TextRun = string | { strong: string };

export type BenefitBlock =
  | { kind: 'heading'; text: string }
  | { kind: 'paragraph'; content: TextRun[] }
  | { kind: 'list'; items: { title?: string; text: string }[] };

export interface ServiceContent {
  /** URL segment under /services/. Changing it breaks existing links. */
  slug: string;
  menuLabel: string;
  title: string;
  bannerText: string;
  intro: string;
  image: string;
  whatHappens: string;
  benefits: BenefitBlock[];
  faqs: Faq[];
}
