import React, { createContext, useCallback, useContext, useState } from "react";
import { Toast, ToastContainer } from "react-bootstrap";

export type ShowWarningsFn = (
  title: string,
  messages: readonly string[],
) => void;

interface Warning {
  id: number;
  title: string;
  messages: readonly string[];
}

const WarningContext = createContext<ShowWarningsFn>(() => {});

/**
 * 処理自体は成功したが、利用者に知らせたいことがあるときに、警告を表示する関数を返す。
 * 警告は、ページを遷移しても利用者が閉じるまで残る
 */
export const useShowWarnings = (): ShowWarningsFn => useContext(WarningContext);

export const WarningProvider: React.FC<React.PropsWithChildren> = ({
  children,
}) => {
  const [warnings, setWarnings] = useState<readonly Warning[]>([]);

  const showWarnings = useCallback<ShowWarningsFn>((title, messages) => {
    setWarnings((prev) => [
      ...prev,
      { id: (prev.at(-1)?.id ?? 0) + 1, title, messages },
    ]);
  }, []);

  const close = (id: number) =>
    setWarnings((prev) => prev.filter((warning) => warning.id !== id));

  return (
    <WarningContext.Provider value={showWarnings}>
      {children}
      <ToastContainer
        containerPosition="fixed"
        position="bottom-center"
        className="p-3"
      >
        {warnings.map(({ id, title, messages }) => (
          <Toast key={id} className="bg-body" onClose={() => close(id)}>
            <Toast.Header
              closeLabel="警告を閉じる"
              className="bg-warning-subtle text-warning-emphasis"
            >
              <i
                className="bi bi-exclamation-triangle-fill me-2"
                aria-hidden="true"
              ></i>
              <strong className="me-auto">{title}</strong>
            </Toast.Header>
            <Toast.Body>
              <ul className="mb-0 ps-3">
                {messages.map((message, i) => (
                  <li key={i}>{message}</li>
                ))}
              </ul>
            </Toast.Body>
          </Toast>
        ))}
      </ToastContainer>
    </WarningContext.Provider>
  );
};
