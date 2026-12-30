import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { RuntimeKernel } from "../core/runtime/kernel/RuntimeKernel";
import { StateModule } from "../core/runtime/modules/StateModule";
import { SessionModule } from "../core/runtime/modules/SessionModule";
import { EventRecorder } from "../core/runtime/modules/EventRecorder";
import { WorkspaceModule } from "../core/runtime/modules/WorkspaceModule";

export const RuntimeContext = createContext<RuntimeKernel | null>(null);

function createKernel() {
  const kernel = new RuntimeKernel({});
  kernel.context.registry.register(new StateModule());
  kernel.context.registry.register(new SessionModule());
  kernel.context.registry.register(new EventRecorder());
  kernel.context.registry.register(new WorkspaceModule());
  return kernel;
}

export function RuntimeProvider({ children }: { children: ReactNode }) {
  // Created during the first render because children read it in that same render.
  const [kernel] = useState(createKernel);

  useEffect(() => {
    // Expose to Developer Inspector
    (window as any).__runtimeKernel = kernel;
  }, [kernel]);

  return (
    <RuntimeContext.Provider value={kernel}>
      {children}
    </RuntimeContext.Provider>
  );
}

export function useRuntime() {
  const kernel = useContext(RuntimeContext);
  if (!kernel) {
    throw new Error("useRuntime must be used within RuntimeProvider");
  }
  return kernel;
}
