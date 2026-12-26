"use client";

import { useMe } from "@/hooks/useAdmin";
import { ErrorNote, Loading } from "@/components/ui/Feedback";
import { DataCard } from "./DataCard";
import { DeleteAccountCard } from "./DeleteAccountCard";
import { ProfileForm } from "./ProfileForm";

/** /settings: my profile and study settings, my data, and leaving. */
export function SettingsPage() {
  const me = useMe();
  return (
    <div className="mx-auto w-full max-w-2xl space-y-5">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-ink">Settings</h1>
        <p className="text-sm text-stone-600">
          Your profile, your study goal, and your data.
        </p>
      </div>
      {me.isError ? (
        <ErrorNote error={me.error} />
      ) : !me.data ? (
        <Loading />
      ) : (
        <>
          <ProfileForm me={me.data} />
          <DataCard />
          <DeleteAccountCard me={me.data} />
        </>
      )}
    </div>
  );
}
