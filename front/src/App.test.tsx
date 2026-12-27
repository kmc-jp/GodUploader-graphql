import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React from "react";
import { RelayEnvironmentProvider } from "react-relay";
import { createMemoryRouter, RouterProvider } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { App } from "./App";

const SITE_TITLE = "God Illust Uploader";

// 読み込みに少し時間のかかる画像。SuspenseImage がサスペンドする状況を再現する
class SlowImage {
  onload: (() => void) | null = null;
  set src(_: string) {
    setTimeout(() => this.onload?.(), 10);
  }
}

const renderApp = () => {
  const environment = createMockEnvironment();
  // 1回の遷移で複数のクエリが発行されうるので、十分な数を登録しておく
  for (let i = 0; i < 100; i++) {
    environment.mock.queueOperationResolver((operation) => {
      const { id } = operation.request.variables;
      return MockPayloadGenerator.generate(operation, {
        Query: () => ({
          artworkWithBidirectional: {
            __typename: "Artwork",
            id,
            title: `作品${id}`,
            account: { name: "テスト" },
            // 作品ごとに異なる、未読み込みの画像を表示させる
            previousArtwork: {
              id: `${id}-previous`,
              nsfw: false,
              topIllust: { thumbnailUrl: `/${id}-previous.png` },
            },
            nextArtwork: null,
          },
        }),
      });
    });
  }

  const router = createMemoryRouter([{ path: "*", element: <App /> }]);
  render(
    <RelayEnvironmentProvider environment={environment}>
      <RouterProvider router={router} />
    </RelayEnvironmentProvider>,
  );
  return router;
};

describe("ページのタイトル", () => {
  beforeEach(() => {
    // 本番では index.html に書かれている
    document.title = SITE_TITLE;
    vi.stubGlobal("Image", SlowImage);
    vi.stubGlobal("scrollTo", vi.fn());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  test("トップページと作品詳細ページを行き来しても、ページに合ったタイトルになる", async () => {
    const user = userEvent.setup();
    const router = renderApp();
    await screen.findByRole("heading", { name: "利用者達" });
    expect(document.title).toBe(SITE_TITLE);

    for (const id of ["1", "2", "3"]) {
      await React.act(() => router.navigate(`/artwork/${id}`));
      await screen.findByRole("heading", { name: `作品${id}` });
      await waitFor(() =>
        expect(document.title).toBe(
          `作品${id} - テストのイラスト - ${SITE_TITLE}`,
        ),
      );

      await user.click(screen.getByRole("link", { name: /God Illust/ }));
      await screen.findByRole("heading", { name: "利用者達" });
      await waitFor(() => expect(document.title).toBe(SITE_TITLE));
    }
  });
});
