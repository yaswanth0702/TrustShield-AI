import { chromium, expect, test } from '@playwright/test';
import { createHash, randomUUID } from 'node:crypto';
import { realpathSync } from 'node:fs';
import { resolve } from 'node:path';

test('unpacked extension signs in, requires consent, scans and signs out', async ({ request }) => {
  const api = 'http://127.0.0.1:8080';
  const email = randomUUID() + '@example.invalid';
  const password = 'Fixture-' + randomUUID();
  const registration = await request.post(api + '/api/auth/register', {
    data: { email, password, confirmPassword: password, fullName: 'Extension Tester', acceptTerms: true }
  });
  expect(registration.status()).toBe(201);

  const extension = realpathSync(resolve(__dirname, '../../extension'));
  // Chromium derives the ID of an unpacked extension from its absolute path.
  const pathBytes = Buffer.from(extension, process.platform === 'win32' ? 'utf16le' : 'utf8');
  const id = createHash('sha256').update(pathBytes).digest('hex').slice(0, 32)
    .replace(/[0-9a-f]/g, digit => 'abcdefghijklmnop'[parseInt(digit, 16)]);
  const context = await chromium.launchPersistentContext('', {
    channel: 'chromium',
    args: ['--disable-extensions-except=' + extension, '--load-extension=' + extension]
  });
  try {
    const popup = await context.newPage();
    await popup.goto('chrome-extension://' + id + '/popup.html');
    await popup.getByLabel('Email').fill(email);
    await popup.getByLabel('Password').fill(password);
    await popup.getByRole('button', { name: 'Sign in' }).click();
    await expect(popup.locator('#login')).toBeEnabled();
    expect(await popup.getByRole('status').innerText(), 'Extension login response').toBe('');
    await expect(popup.locator('#user')).toHaveText(email);

    await popup.getByLabel('Scan type').selectOption('TEXT');
    await popup.getByLabel('Content', { exact: true }).fill('Synthetic extension fixture');
    await popup.getByRole('button', { name: 'Analyze' }).click();
    await expect(popup.getByRole('status')).toHaveText('Confirm consent first.');
    await popup.getByRole('checkbox').check();
    await popup.getByRole('button', { name: 'Analyze' }).click();
    await expect(popup.getByRole('status')).toHaveText('Assessment saved.');
    await expect(popup.locator('#result')).toContainText(/Scan ID: [0-9a-f-]{36}/i);

    await popup.getByRole('button', { name: 'Sign out' }).click();
    await expect(popup.getByRole('status')).toHaveText('Signed out.');
    await expect(popup.getByLabel('Email')).toBeVisible();
    await expect(popup.locator('#result')).toBeHidden();
  } finally {
    await context.close();
  }
});
