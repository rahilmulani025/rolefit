import { SkeletonCard } from "@/components/ui/skeleton";

export default function SettingsLoading() {
  return <div className="max-w-xl" role="status" aria-label="Loading your profile"><SkeletonCard /></div>;
}
