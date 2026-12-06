import { Attendance, ClientStatus, Role, SessionMode } from '../core/models';

/** Dates are shown in the practice's time, whatever the device is set to. */
export const PRACTICE_ZONE = '+0530';

export const ROLE_LABELS: Record<Role, string> = {
  admin: 'Admin',
  counsellor: 'Counsellor',
};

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

const ZONE_MS = (5 * 60 + 30) * 60_000;

/** A moment as the date (YYYY-MM-DD) and time (HH:mm) on a clock in India. */
export function practiceParts(moment: Date | string): { date: string; time: string } {
  const shifted = new Date(new Date(moment).getTime() + ZONE_MS).toISOString();
  return { date: shifted.slice(0, 10), time: shifted.slice(11, 16) };
}

/** The other way round: what the API is sent. */
export function practiceMoment(date: string, time: string): string {
  return `${date}T${time}:00+05:30`;
}
