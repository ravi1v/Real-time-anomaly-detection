import type { Metadata } from "next";
import ConsoleApp from "@/components/console/ConsoleApp";

export const metadata: Metadata = { title: "SENTINEL // Console" };

export default function ConsolePage() {
  return <ConsoleApp />;
}
