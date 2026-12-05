/** Business details used across the site. Edit them here only. */
export const SITE = {
  name: 'Phoenix Psychological Services',
  url: 'http://phoenixcounselling.in',
  defaultTitle: 'Expert Therapist & Counselor in Chennai - Phoenix',
  defaultDescription:
    'Phoenix Psychological Services in Chennai offers personalized online and offline counselling and therapy for a balanced and resilient life.',
  blogUrl: 'https://blog.phoenixcounselling.in/',
  msme: 'MSME=UDYAM-MH-27-0041103',
  phones: ['+91 9643448705', '+91 9867605239'],
  email: 'phoenixforcounselling@gmail.com',
  addressLines: [
    'Square Spaces- Business Centre,',
    'Paneer Nagar, Mogappair East, Chennai,',
    'Tamil Nadu - 600037.',
  ],
  whatsappUrl: 'https://wa.me/+919643448705',
  social: [
    {
      label: 'Facebook',
      icon: 'bi-facebook',
      url: 'https://www.facebook.com/Mrs-Uma-Maheswari-Psychological-Counselor-and-Therapist-112902650512713/',
    },
    {
      label: 'Instagram',
      icon: 'bi-instagram',
      url: 'https://www.instagram.com/phoenix_psychological_therapy/',
    },
    {
      label: 'LinkedIn',
      icon: 'bi-linkedin',
      url: 'https://www.linkedin.com/in/uma-maheswari-71356b52/',
    },
  ],
  calendly: {
    default: 'https://calendly.com/phoenix_counselling/phoenix-counselling',
    // TODO: confirm with the owner whether the home page should use the default account too.
    youngMinds: 'https://calendly.com/uma_phoenix_counselling',
  },
  elfsightWidgetClass: 'elfsight-app-1bbea81d-e5b9-4391-a01e-c516660365fd',
} as const;
