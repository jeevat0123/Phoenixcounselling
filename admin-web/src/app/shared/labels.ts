import { Attendance, ClientStatus, SessionMode } from '../core/models';

/** Dates are shown in the practice's time, whatever the device is set to. */
export const PRACTICE_ZONE = '+0530';

export const STATUS_LABELS: Record<ClientStatus, string> = {
  enquiry: 'Enquiry',
  active: 'Active',
  paused: 'Paused',
  closed: 'Closed',
};

export const MODE_LABELS: Record<SessionMode, string> = {
  in_person: 'In person',
  online: 'Online',
  phone: 'Phone',
};

export const ATTENDANCE_LABELS: Record<Attendance, string> = {
  scheduled: 'Scheduled',
  attended: 'Attended',
  cancelled: 'Cancelled',
  no_show: 'Did not come',
};

/** WhatsApp needs the country code; ten digits on their own are taken to be Indian. */
export function whatsappLink(phone: string): string {
  let digits = phone.replace(/\D/g, '');
  if (!phone.trim().startsWith('+')) {
    digits = digits.replace(/^0+/, '');
    if (digits.length === 10) {
      digits = `91${digits}`;
    }
  }
  return `https://wa.me/${digits}`;
}

export function telLink(phone: string): string {
  return `tel:${phone.replace(/\s/g, '')}`;
}
