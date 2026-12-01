// Tier: chrome. Privacy information and a browser preference are settings.
import * as React from 'react';
import XalianNavbar from '@/components/navbar';
import { FormPage } from '@/components/system/layout';
import { LiveRegion } from '@/components/system/a11y';
import { usePageTitle } from '@/components/system/head';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { isOptedOut, setOptedOut, subscribePreference } from '@/lib/analytics';

export default function PrivacyPage() {
  usePageTitle('Privacy');
  const [optedOut, setChoice] = React.useState(isOptedOut);
  const [message, setMessage] = React.useState('');
  React.useEffect(() => subscribePreference(() => setChoice(isOptedOut())), []);
  const change = (value: boolean) => {
    const saved = setOptedOut(value);
    setChoice(isOptedOut());
    setMessage(saved ? (value ? 'Analytics is off for this browser.' : 'Your preference is saved. Browser privacy signals still take priority.') : 'Analytics is off for this visit. Your browser could not save the preference; keep Do Not Track or Global Privacy Control on to opt out on future visits.');
  };
  return (
    <main id="main" data-tier="chrome" className="min-h-screen bg-room font-body text-ink">
      <XalianNavbar />
      <FormPage className="pb-12" masthead={{ kicker: 'Site settings', title: 'Privacy', subtitle: 'Simple counts, with a choice for this browser.' }}>
        <div className="space-y-8 text-body leading-relaxed">
          <section aria-labelledby="counted-heading">
            <h2 id="counted-heading" className="type-heading mb-3">What we count</h2>
            <p>We use PostHog to count visits, return visits, pages opened, game starts and finishes, creature generations, and story parts opened. Counts include game outcomes and rounded run times, plus broad browser, device, and traffic-source information. Record IDs, search terms, and query strings are removed from page paths.</p>
          </section>
          <section aria-labelledby="private-heading">
            <h2 id="private-heading" className="type-heading mb-3">What stays private</h2>
            <p>Analytics never collects names, emails, account details, anything you type, creature IDs, or generation seeds. There are no recordings of your screen, surveys, heatmaps, or automatic click tracking.</p>
          </section>
          <section aria-labelledby="storage-heading">
            <h2 id="storage-heading" className="type-heading mb-3">No analytics cookies</h2>
            <p>Analytics uses no cookies. An anonymous browser ID in localStorage helps count return visits without connecting them to an account. Your opt-out choice is also saved in localStorage and applies to this browser. These analytics settings do not change the separate storage used to sign in or save games.</p>
          </section>
          <Card>
            <CardHeader><CardTitle><h2>Choose what is counted</h2></CardTitle></CardHeader>
            <CardContent className="space-y-4">
              <div className="flex min-h-11 items-center justify-between gap-6">
                <Label htmlFor="analytics-opt-out">Opt out of analytics</Label>
                <Switch id="analytics-opt-out" checked={optedOut} onCheckedChange={change} aria-describedby="analytics-choice-help" />
              </div>
              <p id="analytics-choice-help" className="text-small text-ink-2">When this switch is on, analytics stops immediately. Global Privacy Control and Do Not Track are always honored, even when the switch is off.</p>
              <LiveRegion>{message}</LiveRegion>
            </CardContent>
          </Card>
        </div>
      </FormPage>
    </main>
  );
}
