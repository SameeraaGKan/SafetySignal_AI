import { Outlet } from "react-router-dom";

import { IntakeStepper } from "../../components/public/IntakeStepper";
import { PublicHeader } from "../../components/public/PublicHeader";

export function PublicLayout() {
  return (
    <div className="relative min-h-screen overflow-x-hidden">
      {/* Decorative gradient backdrop — fixed so glass panels have something
          to actually show translucency against as the page scrolls. */}
      <div className="pointer-events-none fixed inset-0 -z-10 bg-[#f6fafd]">
        <div className="absolute -top-32 -left-24 h-96 w-96 rounded-full bg-brand-icy opacity-40 blur-3xl" />
        <div className="absolute top-1/3 -right-32 h-[28rem] w-[28rem] rounded-full bg-brand-amethyst opacity-[0.12] blur-3xl" />
        <div className="absolute bottom-0 left-1/4 h-80 w-80 rounded-full bg-brand-baltic opacity-[0.10] blur-3xl" />
      </div>

      <PublicHeader />

      <main className="mx-auto flex max-w-5xl items-start gap-8 px-6 py-12">
        <IntakeStepper />
        <div className="flex-1">
          <Outlet />
        </div>
      </main>
    </div>
  );
}
