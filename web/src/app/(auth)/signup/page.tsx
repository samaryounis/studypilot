import { Suspense } from "react";
import { SignupForm } from "@/components/auth/SignupForm";

export default function SignupPage() {
  // The form reads ?code= from the link.
  return (
    <Suspense>
      <SignupForm />
    </Suspense>
  );
}
