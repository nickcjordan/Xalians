import * as React from 'react';
import { track } from '@/lib/analytics';
import { Link } from 'react-router';
import { Hub } from 'aws-amplify/utils';
import { toast } from 'sonner';
import type { CreatureRecord as XalianRecord } from '@xalians/content/creature';

import XalianNavbar from '../components/navbar';
import RecordView from '../components/record/RecordView';
import { speciesName } from '../components/record/vocabulary';
import SignInModal from '../components/auth/signInModal';
import VerifyEmailModal from '../components/auth/verifyEmailModal';
import * as authUtil from '../utils/authUtil';
import * as dbApi from '../utils/dbApi';

import { Shell, Masthead } from '@/components/system/masthead';
import { HelixSpinner } from '@/components/system/brand';
import { EmptyState } from '@/components/system/record';
import { Callout } from '@/components/system/readouts';
import { LiveRegion } from '@/components/system/a11y';
import { usePageTitle } from '@/components/system/head';
import { Card } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { ToggleGroup, ToggleGroupItem } from '@/components/ui/toggle-group';

/**
 * Tier: chrome. The Generator: pull the lever, watch a creature that has never
 * existed before come out of it.
 *
 * The two branches are the platform's free lever and its product
 * (docs/design/xalians-platform-vision-and-economy.md section 3). Signed out,
 * GET /xalians/showroom generates a real v5 creature record that nobody owns and
 * the server never stored: infinite pulls, nothing kept. Signed in,
 * POST /xalians generates one and it is the caller's from the moment it
 * exists, so there is no separate "keep" step to get wrong.
 */

type Mode = 'showroom' | 'owned';
type AuthUser = { username: string; hasVerifiedEmail: boolean } | null;

// The profile controls the range of possible outcomes while ownership independently
// controls whether the generated Xalian is saved. The choice lasts for this browser
// session only; it is not a persisted account setting.
type GeneratorProfile = 'showroom' | 'full';
const PROFILE_STORAGE_KEY = 'xalians.generatorProfile';

const PROFILE_COPY: Record<GeneratorProfile, { label: string; summary: string }> = {
	showroom: {
		label: 'Commoner',
		summary: 'The everyday range: every creature comes out with a standard finish. What most Xalians are.',
	},
	full: {
		label: 'Full spectrum',
		summary: 'The whole range: a rare finish (gleam, prismatic or eclipse) can turn up. Everything the Generator can print.',
	},
};

function readStoredProfile(): GeneratorProfile {
	try {
		const stored = window.sessionStorage.getItem(PROFILE_STORAGE_KEY);
		return stored === 'full' ? 'full' : 'showroom';
	} catch {
		return 'showroom';
	}
}

function GeneratorPage() {
	usePageTitle('Generate a Xalian');
	const [record, setRecord] = React.useState<XalianRecord | null>(null);
	const [mode, setMode] = React.useState<Mode>('showroom');
	const [isGenerating, setIsGenerating] = React.useState(true);
	const [loggedInUser, setLoggedInUser] = React.useState<AuthUser>(null);
	const [signInShow, setSignInShow] = React.useState(false);
	const [verifyEmailShow, setVerifyEmailShow] = React.useState(false);
	const [pendingUsername, setPendingUsername] = React.useState<string | undefined>();
	const [profile, setProfile] = React.useState<GeneratorProfile>(() => readStoredProfile());

	const signedIn = !!loggedInUser;
	const profileCopy = PROFILE_COPY[profile];
	const generatorSubtitle = signedIn
		? profile === 'showroom'
			? 'Print a commoner and save it directly to your collection.'
			: 'Explore the full range of possible Xalians. Every creature you print is saved to your collection.'
		: profile === 'showroom'
		? 'Preview everyday Xalians without saving them. Sign in to keep the next one.'
		: 'Preview the full range of Xalians without saving them. Sign in to keep the next one.';

	// The header key holds its "Printing" state for at least this long even when
	// the API answers sooner, so the print never reads as instant.
	const MIN_PRINT_MS = 600;

	const generate = React.useCallback((asOwner: boolean, forProfile: GeneratorProfile) => {
		setIsGenerating(true);
		const startedAt = Date.now();
		const request = asOwner
			? dbApi.callGenerateXalian(undefined, forProfile)
			: dbApi.callShowroomXalian(forProfile).then((result: any) => result.record);
		const settle = (fn: () => void) => {
			const elapsed = Date.now() - startedAt;
			const remaining = MIN_PRINT_MS - elapsed;
			if (remaining > 0) {
				window.setTimeout(fn, remaining);
			} else {
				fn();
			}
		};
		return request
			.then((generated: XalianRecord) => {
				// Session resolution only supplies a boolean; account details stay here.
				void authUtil.currentUser()
					.then((user: unknown) => track('creature_generated', { signed_in: !!user, destination: asOwner ? 'owned' : 'showroom' }))
					.catch(() => track('creature_generated', { signed_in: asOwner, destination: asOwner ? 'owned' : 'showroom' }));
				settle(() => {
					setRecord(generated);
					setMode(asOwner ? 'owned' : 'showroom');
					setIsGenerating(false);
				});
			})
			.catch(() => {
				settle(() => {
					setIsGenerating(false);
					toast.error('The Generator did not answer. Try again.');
				});
			});
	}, []);

	const handleProfileChange = React.useCallback((value: string) => {
		if (value !== 'showroom' && value !== 'full') return;
		setProfile(value);
		try {
			window.sessionStorage.setItem(PROFILE_STORAGE_KEY, value);
		} catch {
			// sessionStorage unavailable (private mode, blocked site data); the choice
			// just does not survive a reload, which is fine for a session-only control.
		}
	}, []);

	// The session is resolved here rather than waited for from the navbar: the
	// navbar only calls back when the user signs in or out during this visit,
	// so arriving with a session already open would otherwise read as anonymous.
	React.useEffect(() => {
		let cancelled = false;
		authUtil
			.currentUser()
			.then((data: any) => {
				if (cancelled) return;
				if (data && data.attributes) {
					setLoggedInUser(authUtil.buildAuthState(data));
				}
			})
			.catch(() => {
				// signed out; the showroom is the right branch
			});
		return () => {
			cancelled = true;
		};
	}, []);

	// The first record is always an unowned preview, even for a signed-in visitor:
	// arriving on the page should never spend anything or write to the registry.
	React.useEffect(() => {
		generate(false, profile);
		// eslint-disable-next-line react-hooks/exhaustive-deps
	}, []);

	React.useEffect(() => {
		const authListener = (data: any) => {
			if (data.payload.event === 'signedIn') {
				setSignInShow(false);
				authUtil.currentUser().then((user: any) => {
					if (user) setLoggedInUser(authUtil.buildAuthState(user));
				});
			}
			if (data.payload.event === 'signedOut') {
				setLoggedInUser(null);
			}
		};
		const stopListening = Hub.listen('auth', authListener);
		return stopListening;
	}, []);

	return (
		<React.Fragment>
			<XalianNavbar authAlertCallback={setLoggedInUser} />

			<main id="main" className="min-h-screen bg-room text-ink font-body" data-tier="chrome">
				<Shell className="pb-16">
					<Masthead
						kicker="Generator"
						title="Generator"
						subtitle={generatorSubtitle}
						aside={
							<Button
								disabled={isGenerating}
								aria-busy={isGenerating}
								onClick={() => generate(signedIn, profile)}
							>
								{isGenerating ? 'Printing' : record ? 'Generate another' : 'Generate a Xalian'}
							</Button>
						}
					/>

					<Card variant="glass" className="mb-6 flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
						<div className="min-w-0">
							<p className="type-legend m-0">Generation range</p>
							<p className="measure mt-1 m-0 font-body text-small text-ink-2">
								<strong className="text-ink">{profileCopy.label}:</strong> {profileCopy.summary} Applies to the next
								Xalian you generate.
							</p>
						</div>
						<ToggleGroup
							type="single"
							variant="outline"
							value={profile}
							onValueChange={(value: string) => {
								if (value) handleProfileChange(value as GeneratorProfile);
							}}
							aria-label="Generation range"
							className="shrink-0"
						>
							<ToggleGroupItem value="showroom">Commoner</ToggleGroupItem>
							<ToggleGroupItem value="full">Full spectrum</ToggleGroupItem>
						</ToggleGroup>
					</Card>

					<LiveRegion>
						{isGenerating ? 'Generating a Xalian' : record ? `Generated a ${speciesName(record.species)}` : ''}
					</LiveRegion>

					{isGenerating ? (
						<Card variant="glass" className="flex min-h-[320px] flex-col items-center justify-center gap-3 text-center">
							<HelixSpinner size="lg" />
							<span className="type-legend">Generating</span>
						</Card>
					) : record ? (
						<React.Fragment>
							{mode === 'owned' ? (
								<Callout variant="viable" title="Kept" className="mb-6">
									<p className="m-0">This one is yours. It is in the registry under your name.</p>
									<div className="mt-3 flex flex-wrap gap-2">
										<Button variant="secondary" asChild>
											<Link to="/account">See your Xalians</Link>
										</Button>
									</div>
								</Callout>
							) : signedIn ? (
								<Callout variant="note" title="Not saved" className="mb-6">
									<p className="m-0">
										The first creature is a preview, so it was not saved. Generate again and the next creature will be
										written to your collection.
									</p>
								</Callout>
							) : (
								<Callout variant="note" title="Not saved" className="mb-6">
									<p className="m-0">
										Previews are not kept. This one disappears when you generate the next. Sign in and every Xalian the
										Generator prints for you is written to the registry under your name.
									</p>
									<div className="mt-3">
										<Button variant="secondary" onClick={() => setSignInShow(true)}>
											Sign in to generate
										</Button>
									</div>
								</Callout>
							)}

							<Card
								key={record.id}
								variant="glass"
								className="animate-in fade-in duration-[240ms] ease-out motion-safe:slide-in-from-bottom-2 motion-reduce:duration-[120ms]"
							>
								<RecordView
									record={record}
									kicker={mode === 'owned' ? 'Yours' : 'Unowned preview'}
									recordLink={mode === 'owned' ? `/xalian/${record.id}` : undefined}
								/>
							</Card>
						</React.Fragment>
					) : (
						<EmptyState legend="No Xalian yet">
							Press Generate and the Generator prints one.
						</EmptyState>
					)}
				</Shell>
			</main>

			<SignInModal
				show={signInShow}
				callback={() => {}}
				onHide={() => setSignInShow(false)}
				mustVerifyEmailCallback={(name) => {
					setPendingUsername(name);
					setVerifyEmailShow(true);
				}}
				username={pendingUsername}
			/>

			<VerifyEmailModal
				show={verifyEmailShow}
				callback={() => {
					setVerifyEmailShow(false);
					setSignInShow(true);
				}}
				onHide={() => setVerifyEmailShow(false)}
				username={pendingUsername}
			/>
		</React.Fragment>
	);
}

export default GeneratorPage;
