import { Type } from '@angular/core';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { AuthStore } from '../core/auth.store';
import { Harness, ME, UNAUTHORIZED, setUp, submit, type } from '../testing';
import { PasswordFormComponent } from '../shared/password-form.component';
import { CodePageComponent } from './code-page.component';
import { LoginPageComponent } from './login-page.component';
import { SetupPageComponent } from './setup-page.component';

describe('signing in', () => {
  let harness: Harness;
  beforeEach(() => (harness = setUp()));
  afterEach(() => harness.server.verify());

  function render<T>(component: Type<T>): [ComponentFixture<T>, HTMLElement] {
    const fixture = TestBed.createComponent(component);
    fixture.detectChanges();
    return [fixture, fixture.nativeElement as HTMLElement];
  }

  const outcomes = [
    { mfa_required: true, mfa_setup_required: false, goes: '/admin/mfa', step: 'code' },
    { mfa_required: true, mfa_setup_required: true, goes: '/admin/mfa/setup', step: 'setup' },
    { mfa_required: false, mfa_setup_required: false, goes: '/admin', step: null },
  ] as const;

  for (const { goes, step, ...result } of outcomes) {
    it(`goes to ${goes} after the password`, () => {
      const [, page] = render(LoginPageComponent);
      type(page, '[formcontrolname=email]', 'someone@example.test');
      type(page, '[formcontrolname=password]', 'a-long-password');
      submit(page);
      harness.server.expectOne('/api/auth/login').flush(result);
      expect(harness.navigations).toEqual([goes]);
      expect(TestBed.inject(AuthStore).pending()).toBe(step);
    });
  }

  it('shows why sign-in failed and empties the password', () => {
    const [fixture, page] = render(LoginPageComponent);
    submit(page);
    harness.server.expectNone('/api/auth/login');
    type(page, '[formcontrolname=email]', 'someone@example.test');
    type(page, '[formcontrolname=password]', 'wrong');
    submit(page);
    harness.server
      .expectOne('/api/auth/login')
      .flush({ detail: 'Email or password is incorrect.' }, UNAUTHORIZED);
    fixture.detectChanges();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('incorrect');
    expect(page.querySelector<HTMLInputElement>('[formcontrolname=password]')?.value).toBe('');
    expect(harness.navigations).toEqual([]);
  });

  it('accepts a code typed with a space, then loads the account', () => {
    const [, page] = render(CodePageComponent);
    type(page, '[formcontrolname=code]', '123 456');
    page.querySelector<HTMLInputElement>('[formcontrolname=trust]')!.click();
    submit(page);
    const verify = harness.server.expectOne('/api/auth/mfa/verify');
    expect(verify.request.body).toEqual({ code: '123456', trust_device: true });
    verify.flush(null, { status: 204, statusText: 'No Content' });
    harness.server.expectOne('/api/auth/me').flush(ME);
    expect(harness.navigations).toEqual(['/admin']);
  });

  it('stays on the code page after a wrong code', () => {
    const [fixture, page] = render(CodePageComponent);
    type(page, '[formcontrolname=code]', '000000');
    submit(page);
    harness.server
      .expectOne('/api/auth/mfa/verify')
      .flush({ detail: 'That code is not valid.' }, UNAUTHORIZED);
    fixture.detectChanges();
    expect(page.querySelector('[role=alert]')?.textContent).toContain('not valid');
    expect(harness.navigations).toEqual([]);
  });

  it('shows recovery codes once and waits until they are saved', async () => {
    const [fixture, page] = render(SetupPageComponent);
    harness.server
      .expectOne('/api/auth/mfa/setup')
      .flush({ otpauth_uri: 'otpauth://totp/Phoenix:x?secret=ABCDEF&issuer=Phoenix' });
    // Drawing the QR code takes a moment.
    for (let tries = 0; tries < 100 && !page.querySelector('img.qr'); tries++) {
      await new Promise((resolve) => setTimeout(resolve, 10));
      fixture.detectChanges();
    }
    expect(page.querySelector<HTMLImageElement>('img.qr')?.src).toContain('data:image/png');
    expect(page.querySelector('.key')?.textContent).toContain('ABCDEF');
    expect(page.querySelector('details a')?.getAttribute('href')).toContain('otpauth://');

    type(page, '[formcontrolname=code]', '123456');
    submit(page);
    harness.server
      .expectOne('/api/auth/mfa/confirm')
      .flush({ recovery_codes: ['aaaaa-bbbbb', 'ccccc-ddddd'] });
    fixture.detectChanges();
    expect(page.textContent).toContain('aaaaa-bbbbb');
    const buttons = Array.from(page.querySelectorAll('button'));
    const go = buttons.find((button) => button.textContent?.includes('Continue'))!;
    expect(go.disabled).toBeTrue();
    page.querySelector<HTMLInputElement>('input[type=checkbox]')!.click();
    fixture.detectChanges();
    go.click();
    expect(harness.navigations).toEqual(['/admin']);
  });

  it('checks a new password before sending it', () => {
    const [fixture, page] = render(PasswordFormComponent);
    const fill = (current: string, next: string, again: string) => {
      type(page, '[formcontrolname=current]', current);
      type(page, '[formcontrolname=next]', next);
      type(page, '[formcontrolname=again]', again);
      submit(page);
      fixture.detectChanges();
      return page.querySelector('[role=alert]')?.textContent ?? '';
    };
    expect(fill('', '', '')).toContain('all three');
    expect(fill('old', 'short', 'short')).toContain('at least 12');
    expect(fill('old', 'long-enough-password', 'different-password')).toContain('do not match');
    harness.server.expectNone('/api/auth/password');
    expect(fill('old', 'long-enough-password', 'long-enough-password')).toBe('');
    harness.server
      .expectOne('/api/auth/password')
      .flush(null, { status: 204, statusText: 'No Content' });
  });
});
