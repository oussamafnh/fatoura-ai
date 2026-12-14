const listeners = new Set<() => void>();
let version = 0;

export function bumpReceipts() {
  version += 1;
  listeners.forEach((listener) => listener());
}

export function subscribeReceipts(listener: () => void) {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

export const receiptsVersion = () => version;
