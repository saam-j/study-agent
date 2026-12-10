import PhasePage from "@/components/PhasePage";

export default function Page() {
  return <PhasePage title="My Library" description="Your subjects and uploaded study materials." phase="Phase 2" items={["Create subjects and chapters", "Upload PDF and DOCX files", "See processing status and retry failures", "Delete your documents"]} />;
}
