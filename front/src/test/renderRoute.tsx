import { act, render, screen, waitFor } from "@testing-library/react";
import React, { Suspense } from "react";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter, useLocation } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { AppRoutes } from "../AppRoutes";
import { WarningProvider } from "../contexts/WarningContext";

type MockResolvers = NonNullable<
  Parameters<typeof MockPayloadGenerator.generate>[1]
>;

const CurrentPath = () => (
  <div data-testid="path">{decodeURIComponent(useLocation().pathname)}</div>
);

/** 今表示しているページのパス */
export const currentPath = () => screen.getByTestId("path").textContent;

/**
 * 指定したパスのページを描画する。
 * クエリは mockResolvers の値で自動的に解決し、ミューテーションは返り値の関数で解決するまで保留する
 */
export const renderRoute = (path: string, mockResolvers: MockResolvers) => {
  const environment = createMockEnvironment();
  for (let i = 0; i < 20; i++) {
    environment.mock.queueOperationResolver((operation) =>
      operation.request.node.params.operationKind === "mutation"
        ? null
        : MockPayloadGenerator.generate(operation, mockResolvers),
    );
  }
  const executeMutation = vi.spyOn(environment, "executeMutation");

  render(
    <MemoryRouter initialEntries={[path]}>
      <RelayEnvironmentProvider environment={environment}>
        <WarningProvider>
          <Suspense fallback={<div>Loading...</div>}>
            <AppRoutes />
          </Suspense>
        </WarningProvider>
      </RelayEnvironmentProvider>
      <CurrentPath />
    </MemoryRouter>,
  );

  const pendingMutations = () =>
    environment.mock
      .getAllOperations()
      .filter((op) => op.request.node.params.operationKind === "mutation");

  /** 送信されたミューテーションを待って、その input を返す */
  const waitForInput = async () => {
    await waitFor(() => expect(pendingMutations()).toHaveLength(1));
    return pendingMutations()[0].request.variables.input;
  };

  return {
    executeMutation,
    waitForInput,
    /** 保留中のミューテーションを成功させる */
    resolveMutation: async (resolvers?: MockResolvers) => {
      await waitForInput();
      const [operation] = pendingMutations();
      await act(async () =>
        environment.mock.resolve(
          operation,
          MockPayloadGenerator.generate(operation, resolvers),
        ),
      );
    },
    /** 保留中のミューテーションに、GraphQL の errors を返す */
    resolveMutationWithErrors: async (...messages: string[]) => {
      await waitForInput();
      const [operation] = pendingMutations();
      await act(async () =>
        environment.mock.resolve(operation, {
          ...MockPayloadGenerator.generate(operation),
          errors: messages.map((message) => ({ message })),
        } as Parameters<typeof environment.mock.resolve>[1]),
      );
    },
    /** 保留中のミューテーションを、通信エラーなどで失敗させる */
    rejectMutation: async (message: string) => {
      await waitForInput();
      const [operation] = pendingMutations();
      await act(async () =>
        environment.mock.reject(operation, new Error(message)),
      );
    },
  };
};
