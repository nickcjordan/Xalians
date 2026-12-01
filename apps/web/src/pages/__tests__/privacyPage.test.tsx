import * as React from 'react';
import { vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router';
import PrivacyPage from '../privacyPage';
import { OPT_OUT_KEY } from '@/lib/analytics';

vi.mock('@/components/navbar', () => ({ default: () => <nav aria-label="Main navigation" /> }));

beforeEach(() => localStorage.clear());
it('renders the privacy explanation and immediately saves and updates the opt-out switch', () => {
  render(<MemoryRouter><PrivacyPage /></MemoryRouter>);
  expect(screen.getByRole('heading', { name: 'Privacy', level: 1 })).toBeInTheDocument();
  expect(screen.getByText(/Analytics never collects names/)).toBeInTheDocument();
  const toggle = screen.getByRole('switch', { name: 'Opt out of analytics' });
  expect(toggle).toHaveAttribute('aria-checked', 'false');
  fireEvent.click(toggle);
  expect(localStorage.getItem(OPT_OUT_KEY)).toBe('1');
  expect(toggle).toHaveAttribute('aria-checked', 'true');
  fireEvent.click(toggle);
  expect(localStorage.getItem(OPT_OUT_KEY)).toBe('0');
  expect(toggle).toHaveAttribute('aria-checked', 'false');
});
it('reflects an opt-out saved in another tab', () => {
  render(<MemoryRouter><PrivacyPage /></MemoryRouter>);
  localStorage.setItem(OPT_OUT_KEY, '1');
  fireEvent(window, new StorageEvent('storage', { key: OPT_OUT_KEY, newValue: '1' }));
  expect(screen.getByRole('switch')).toHaveAttribute('aria-checked', 'true');
});
