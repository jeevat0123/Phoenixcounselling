import { Faq } from '../../shared/models/faq.model';

export const HIGHLIGHTS = [
  '🚀 Led by an experienced therapist, we offer expert mental health services from individual counselling to family therapy. Our Phoenix provides a secure space for healing and growth.',
  '🌈 Specialized in adolescent and relationship counselling, psychotherapy, and hypnotherapy, We use an eclectic approach with various techniques for lasting transformation',
  '🌺 Committed to holistic health, customized personal counselling, affordable, comfortable, and solution-oriented online and offline counselling.',
  '🌍 Join us in fostering healthier lives, by improving productivity, and enhancing your mental well-being through our professional counselling and guidance. Take the first step to a healthier, happier life at Phoenix Psychological Services.',
  'Confidentiality🔒 | Secure🛡️ | Safe Space🌈 | Vent Out💬',
] as const;

export const STATS = [
  { icon: 'bi-gear', value: '1000+', label: 'FRUITFUL SESSIONS' },
  { icon: 'bi-star', value: '3+', label: 'YEARS' },
  { icon: 'bi-clipboard-data', value: '50+', label: 'TRAINING & WORKSHOP SESSIONS' },
  { icon: 'bi-hand-thumbs-up', value: '200+', label: 'SATISFIED CLIENTS' },
] as const;

export const PROCESS_STEPS = [
  'Discovery call',
  'Book Appointment',
  'Session',
  'Review & Follow-up',
] as const;

/** `width` fine-tunes the size of each illustration inside its card. */
export const OFFERINGS = [
  {
    title: 'Individual Counselling',
    image: 'services/individual-counselling',
    width: '86%',
  },
  { title: 'Family therapy', image: 'home/family-therapy', width: '80%' },
  {
    title: 'Adolescent Counselling',
    image: 'services/adolescent-counselling',
    width: '100%',
  },
  {
    title: 'Corporate wellness program (EAP)',
    image: 'home/corporate-wellness',
    width: '80%',
  },
  {
    title: 'Mental health advocacy',
    image: 'home/mental-health-advocacy',
    width: '64%',
  },
  {
    title: 'Workshops & Training',
    image: 'home/workshops-training',
    width: '85%',
  },
] as const;

export const HOME_FAQS: readonly Faq[] = [
  {
    question: 'What issues can a psychological counselor or therapist in Chennai help with?',
    answer:
      'Therapists can assist with anxiety, depression, stress management, relationship challenges, trauma, phobias, grief, self-esteem issues, and more.',
  },
  {
    question: 'How do I know if I need therapy?',
    answer:
      'If you’re feeling overwhelmed, stuck, or struggling to cope with emotions or daily life, therapy can provide tools and support to improve your mental well-being.',
  },
  {
    question: 'What should I expect during my first session?',
    answer:
      'Your first session typically involves discussing your concerns, goals for therapy, and creating a personalized plan tailored to your needs.',
  },
  {
    question: 'Are sessions confidential?',
    answer:
      'Yes, therapy and counselling sessions are confidential. Exceptions may apply if there’s a risk of harm to yourself or others, as per professional ethics and legal obligations.',
  },
  {
    question: 'Do phoenix psychological service offer online sessions?',
    answer:
      'Many therapists provide both online and offline sessions to accommodate your preferences and ensure flexibility.',
  },
];
