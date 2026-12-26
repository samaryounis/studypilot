"use client";

import Link from "next/link";
import { useMemo, useState } from "react";
import { useUpdateMe } from "@/hooks/useSettings";
import type { Me } from "@/lib/api/types";
import { duration } from "@/lib/plans";
import {
  GOAL_MAX,
  NAME_MAX,
  deviceTimeZone,
  draftFrom,
  profileChanges,
  timeZoneList,
  zoneLabel,
} from "@/lib/settings";
import { authEnabled, getSupabase } from "@/lib/supabase/client";
import { Button } from "@/components/ui/Button";
import { Card, CardTitle } from "@/components/ui/Card";
import { ErrorNote } from "@/components/ui/Feedback";
import { Input, Label, Select } from "@/components/ui/Field";

/** Name, daily goal and time zone, saved together. */
export function ProfileForm({ me }: { me: Me }) {
  const save = useUpdateMe();
  const [draft, setDraft] = useState(() => draftFrom(me));
  const [saved, setSaved] = useState(false);
  const device = useMemo(() => deviceTimeZone(), []);
  const zones = useMemo(
    () =>
      timeZoneList(me.timezone, device).map((zone) => ({
        zone,
        label: zoneLabel(zone),
      })),
    [me.timezone, device],
  );
  const { changes, error } = profileChanges(me, draft);
  const changed = Object.keys(changes).length > 0;
  // Edited at all, even into something that can't be saved yet.
  const dirty = JSON.stringify(draft) !== JSON.stringify(draftFrom(me));
  const goal = Number(draft.goal);

  const edit = (field: keyof typeof draft, value: string) => {
    setDraft((d) => ({ ...d, [field]: value }));
    setSaved(false);
  };

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    if (error || !changed) return;
    save.mutate(changes, {
      onSuccess: (updated) => {
        setDraft(draftFrom(updated));
        setSaved(true);
      },
    });
  };

  return (
    <Card>
      <CardTitle>Profile</CardTitle>
      <form onSubmit={submit} className="mt-4 space-y-5" noValidate>
        <label className="block">
          <Label>Name</Label>
          <Input
            value={draft.name}
            maxLength={NAME_MAX}
            autoComplete="name"
            onChange={(e) => edit("name", e.target.value)}
          />
        </label>

        <div>
          <Label>Email</Label>
          <p className="text-sm text-ink">{me.email}</p>
          {authEnabled && (
            <div className="mt-1 flex flex-wrap gap-x-4 text-sm font-semibold">
              <Link
                href="/set-password"
                className="text-brand-800 hover:underline"
              >
                Change password
              </Link>
              <button
                type="button"
                onClick={() => void getSupabase().auth.signOut()}
                className="text-brand-800 hover:underline"
              >
                Sign out
              </button>
            </div>
          )}
        </div>

        <label className="block">
          <Label>Daily study goal</Label>
          <div className="flex items-center gap-2">
            <Input
              type="number"
              inputMode="numeric"
              min={0}
              max={GOAL_MAX}
              step={5}
              value={draft.goal}
              onChange={(e) => edit("goal", e.target.value)}
              className="w-28"
              aria-describedby="goal-hint"
            />
            <span className="text-sm text-stone-600">
              minutes a day
              {Number.isInteger(goal) && goal > 59
                ? ` (${duration(goal)})`
                : ""}
            </span>
          </div>
          <p id="goal-hint" className="mt-1 text-xs text-stone-500">
            The dashed line on your study-time chart in Stats, and the starting
            point for a new study plan. 0 means no goal.
          </p>
        </label>

        <div>
          <label className="block">
            <Label>Time zone</Label>
            <Select
              value={draft.timezone}
              onChange={(e) => edit("timezone", e.target.value)}
              aria-describedby="zone-hint"
            >
              {zones.map(({ zone, label }) => (
                <option key={zone} value={zone}>
                  {label}
                </option>
              ))}
            </Select>
          </label>
          <p id="zone-hint" className="mt-1 text-xs text-stone-500">
            Your streak, daily stats, plan days and reminders follow this time
            zone.
          </p>
          {device && device !== draft.timezone && (
            <button
              type="button"
              onClick={() => edit("timezone", device)}
              className="mt-1 text-sm font-semibold text-brand-800 hover:underline"
            >
              Use this device’s time zone: {zoneLabel(device)}
            </button>
          )}
        </div>

        {dirty && error && (
          <p role="alert" className="text-sm font-semibold text-rose-800">
            {error}
          </p>
        )}
        {save.isError && <ErrorNote error={save.error} />}
        <div className="flex items-center gap-3">
          <Button
            type="submit"
            disabled={!changed || Boolean(error) || save.isPending}
          >
            {save.isPending ? "Saving…" : "Save changes"}
          </Button>
          <span aria-live="polite" className="text-sm text-stone-600">
            {saved && !dirty ? "Saved." : ""}
          </span>
        </div>
      </form>
    </Card>
  );
}
