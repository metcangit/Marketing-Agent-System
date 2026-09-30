import ResetPasswordForm from "./ResetPasswordForm";

export default async function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token = "" } = await searchParams;
  return (
    <div className="mx-auto flex min-h-[80vh] max-w-sm items-center">
      <div className="w-full rounded-lg border border-neutral-800 bg-[#14171b] p-6">
        <h1 className="text-lg font-semibold text-white">Choose a new password</h1>
        <p className="mt-1 text-sm text-neutral-400">Use at least 10 characters.</p>
        <ResetPasswordForm token={token} />
      </div>
    </div>
  );
}
