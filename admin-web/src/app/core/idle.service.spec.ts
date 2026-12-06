import { TestBed } from '@angular/core/testing';
import { Harness, setUp } from '../testing';
import { CHANNEL, IdleService } from './idle.service';
import { SessionService } from './session.service';

const MINUTE = 60_000;

describe('IdleService', () => {
  let harness: Harness;
  let idle: IdleService;
  let signOut: jasmine.Spy;
  let now: number;

  beforeEach(() => {
    harness = setUp();
    jasmine.clock().install();
    now = new Date(2026, 11, 6, 10).getTime();
    jasmine.clock().mockDate(new Date(now));
    signOut = spyOn(TestBed.inject(SessionService), 'signOut');
    idle = TestBed.inject(IdleService);
    idle.start();
  });

  afterEach(() => {
    idle.stop();
    jasmine.clock().uninstall();
  });

  const wait = (ms: number) => jasmine.clock().tick(ms);

  it('warns at 13 minutes and signs out at 15', () => {
    wait(13 * MINUTE - 1000);
    expect(idle.secondsLeft()).toBeNull();
    wait(1000);
    expect(idle.secondsLeft()).toBe(120);
    wait(2 * MINUTE);
    expect(signOut).toHaveBeenCalledTimes(1);
    expect(idle.secondsLeft()).toBeNull();
  });

  it('starts again after any activity', () => {
    wait(14 * MINUTE);
    document.dispatchEvent(new Event('keydown'));
    expect(idle.secondsLeft()).toBeNull();
    wait(12 * MINUTE);
    expect(signOut).not.toHaveBeenCalled();
    harness.server.match('/api/auth/me');
  });

  it('is not revived by activity after the computer slept past the limit', () => {
    // The date jumps without the timer having run, as after sleep.
    jasmine.clock().mockDate(new Date(now + 20 * MINUTE));
    document.dispatchEvent(new Event('pointerdown'));
    expect(signOut).toHaveBeenCalledTimes(1);
  });

  it('tells the server while someone is busy, at most once a minute', () => {
    idle.active();
    harness.server.expectNone('/api/auth/me');
    wait(MINUTE);
    idle.active();
    idle.active();
    expect(harness.server.match('/api/auth/me').length).toBe(1);
  });

  it('counts activity in another tab', async () => {
    wait(14 * MINUTE);
    const sender = new BroadcastChannel(CHANNEL);
    const witness = new BroadcastChannel(CHANNEL);
    const delivered = new Promise((resolve) => (witness.onmessage = resolve));
    sender.postMessage('active');
    await delivered;
    sender.close();
    witness.close();
    expect(idle.secondsLeft()).toBeNull();
    wait(12 * MINUTE);
    expect(signOut).not.toHaveBeenCalled();
  });

  it('does nothing once stopped', () => {
    idle.stop();
    wait(30 * MINUTE);
    expect(signOut).not.toHaveBeenCalled();
  });
});
