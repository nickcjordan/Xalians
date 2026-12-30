import * as React from 'react';
import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const auth = vi.hoisted(() => ({ signUp: vi.fn() }));
const toast = vi.hoisted(() => ({ error: vi.fn(), success: vi.fn() }));

vi.mock('../../utils/authUtil', () => auth);
vi.mock('sonner', () => ({ toast }));

import SignUpModal from './signUpModal';

function renderModal(overrides = {}) {
	const props = {
		show: true,
		onHide: vi.fn(),
		callback: vi.fn(),
		switchToSignIn: vi.fn(),
		...overrides,
	};
	render(<SignUpModal {...props} />);
	return props;
}

beforeEach(() => vi.clearAllMocks());

describe('SignUpModal', () => {
	it('shows the password helper before submit', () => {
		renderModal();

		expect(screen.getByText('At least 12 characters.')).toBeInTheDocument();
	});

	it('rejects a password shorter than the pool minimum before calling Cognito', async () => {
		const user = userEvent.setup();
		renderModal();

		await user.type(screen.getByLabelText('Username'), 'nick-user');
		await user.type(screen.getByLabelText('Email address'), 'nick@example.com');
		await user.type(screen.getByLabelText('Password'), 'elevenchars');
		await user.type(screen.getByLabelText('Confirm password'), 'elevenchars');
		await user.click(screen.getByRole('button', { name: 'Create account' }));

		expect((await screen.findAllByText('Password must be at least 12 characters.')).length).toBeGreaterThan(0);
		expect(auth.signUp).not.toHaveBeenCalled();
	});

	it('submits a password that meets the pool minimum', async () => {
		auth.signUp.mockResolvedValue({});
		const user = userEvent.setup();
		const props = renderModal();

		await user.type(screen.getByLabelText('Username'), 'nick-user');
		await user.type(screen.getByLabelText('Email address'), 'nick@example.com');
		await user.type(screen.getByLabelText('Password'), 'twelve-chars');
		await user.type(screen.getByLabelText('Confirm password'), 'twelve-chars');
		await user.click(screen.getByRole('button', { name: 'Create account' }));

		await waitFor(() => expect(auth.signUp).toHaveBeenCalledWith('nick@example.com', 'nick-user', 'twelve-chars'));
		await waitFor(() => expect(props.callback).toHaveBeenCalledWith('nick-user', 'nick@example.com', 'twelve-chars'));
	});

	it('sets the expected autocomplete attributes', () => {
		renderModal();

		expect(screen.getByLabelText('Username')).toHaveAttribute('autocomplete', 'username');
		expect(screen.getByLabelText('Email address')).toHaveAttribute('autocomplete', 'email');
		expect(screen.getByLabelText('Password')).toHaveAttribute('autocomplete', 'new-password');
		expect(screen.getByLabelText('Confirm password')).toHaveAttribute('autocomplete', 'new-password');
	});

	it('swaps to the sign-in dialog from the cross-link', async () => {
		const user = userEvent.setup();
		const props = renderModal();

		await user.click(screen.getByRole('button', { name: 'Sign in.' }));

		expect(props.onHide).toHaveBeenCalledTimes(1);
		expect(props.switchToSignIn).toHaveBeenCalledTimes(1);
	});
});
