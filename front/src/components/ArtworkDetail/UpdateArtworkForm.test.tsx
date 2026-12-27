import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React, { Suspense } from "react";
import {
  graphql,
  RelayEnvironmentProvider,
  useLazyLoadQuery,
} from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { UpdateArtworkModal } from "./UpdateArtworkForm";
import { UpdateArtworkFormTestRendererQuery } from "./__generated__/UpdateArtworkFormTestRendererQuery.graphql";

const testRendererQuery = graphql`
  query UpdateArtworkFormTestRendererQuery($id: ID!) {
    node(id: $id) {
      ... on Artwork {
        ...UpdateArtworkForm_artwork @alias(as: "updateArtworkForm")
      }
      id
    }
  }
`;

const ARTWORK_ID = btoa("Artwork:1");

const TestRenderer = () => {
  const data = useLazyLoadQuery<UpdateArtworkFormTestRendererQuery>(
    testRendererQuery,
    { id: ARTWORK_ID },
  );

  if (!data.node?.updateArtworkForm) return null;

  return <UpdateArtworkModal artworkKey={data.node.updateArtworkForm} />;
};

// ---------------------------------------------------------------------------
// ヘルパー
// ---------------------------------------------------------------------------

const renderUpdateArtworkModal = () => {
  const environment = createMockEnvironment();

  render(
    <RelayEnvironmentProvider environment={environment}>
      <Suspense fallback={<div>Loading...</div>}>
        <TestRenderer />
      </Suspense>
    </RelayEnvironmentProvider>,
  );

  return { environment };
};

/**
 * UpdateArtworkFormTestRendererQuery を解決してモーダルを描画可能にする。
 * artwork に追加フィールドを渡すとデフォルト値を上書きできる。
 */
const resolveArtworkQuery = (
  environment: ReturnType<typeof createMockEnvironment>,
  artwork: Record<string, unknown> = {},
) => {
  act(() => {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        Artwork: () => ({
          id: ARTWORK_ID,
          title: "既存のタイトル",
          caption: "既存のキャプション",
          rating: "safe",
          tags: { edges: [] },
          ...artwork,
        }),
      }),
    );
  });
};

/** 「情報の編集」ボタンを押してモーダルを開く。 */
const openModal = async () => {
  const button = await screen.findByRole("button", { name: "情報の編集" });
  await userEvent.click(button);
};

/**
 * 「保存する」ボタンをクリックし、ミューテーションを解決してコールバック内で変数をアサートする。
 *
 * TagsInput 内の TagSuggestion が発行する TagsInputQuery は、React の遅延 Suspense
 * レンダリングによりミューテーションより後に pendingOperations へ積まれる場合がある。
 * そのため、クエリ系オペレーションを先にすべて解決してからミューテーションを解決する。
 */
const saveAndResolve = async (
  environment: ReturnType<typeof createMockEnvironment>,
  assertVariables: (variables: Record<string, unknown>) => void,
) => {
  await userEvent.click(screen.getByRole("button", { name: "保存する" }));
  await waitFor(() =>
    expect(environment.mock.getAllOperations().length).toBeGreaterThan(0),
  );
  act(() => {
    // query 系オペレーション（TagsInputQuery 等）が末尾にある場合は先に解決する
    let ops = environment.mock.getAllOperations();
    while (
      ops.length > 0 &&
      ops[ops.length - 1].request.node.params.operationKind !== "mutation"
    ) {
      environment.mock.resolveMostRecentOperation((op) =>
        MockPayloadGenerator.generate(op),
      );
      ops = environment.mock.getAllOperations();
    }
    // ミューテーションを解決して変数をアサートする
    environment.mock.resolveMostRecentOperation((operation) => {
      assertVariables(operation.request.variables as Record<string, unknown>);
      return MockPayloadGenerator.generate(operation);
    });
  });
};

// ---------------------------------------------------------------------------
// テスト
// ---------------------------------------------------------------------------

describe("UpdateArtworkModal", () => {
  it("モーダルは初期状態で非表示、「情報の編集」ボタンクリックで表示される", async () => {
    const { environment } = renderUpdateArtworkModal();
    resolveArtworkQuery(environment);

    await screen.findByRole("button", { name: "情報の編集" });
    expect(screen.queryByText("神絵の情報編集")).not.toBeInTheDocument();

    await openModal();

    expect(await screen.findByText("神絵の情報編集")).toBeInTheDocument();
  });

  it("フォームに値を入力して送信すると UpdateArtworkMutation が正しい変数で呼ばれる", async () => {
    const { environment } = renderUpdateArtworkModal();
    resolveArtworkQuery(environment);

    await openModal();

    const titleInput = await screen.findByRole("textbox", { name: /タイトル/ });
    await userEvent.clear(titleInput);
    await userEvent.type(titleInput, "新しいタイトル");

    const captionInput = screen.getByRole("textbox", { name: /キャプション/ });
    await userEvent.clear(captionInput);
    await userEvent.type(captionInput, "新しいキャプション");

    await userEvent.click(screen.getByRole("radio", { name: "R-18" }));

    await saveAndResolve(environment, (vars) => {
      expect(vars).toMatchObject({
        input: {
          id: ARTWORK_ID,
          title: "新しいタイトル",
          caption: "新しいキャプション",
          rating: "r_18",
          tags: [],
        },
      });
    });
  });

  it("タグを追加すると mutation の tags に反映される", async () => {
    const { environment } = renderUpdateArtworkModal();
    resolveArtworkQuery(environment);

    await openModal();

    const tagsInput = document.getElementById("tags") as HTMLInputElement;
    await userEvent.type(tagsInput, "風景{Enter}");

    await saveAndResolve(environment, (vars) => {
      expect(vars).toMatchObject({ input: { tags: ["風景"] } });
    });
  });

  // -------------------------------------------------------------------------
  // 年齢制限
  // -------------------------------------------------------------------------

  describe("年齢制限", () => {
    it.each([
      ["全年齢", "safe"],
      ["R-18", "r_18"],
      ["R-18G", "r_18g"],
    ])(
      "「%s」を選択して送信すると rating が %s になる",
      async (label, expectedRating) => {
        const { environment } = renderUpdateArtworkModal();
        resolveArtworkQuery(environment);

        await openModal();
        await userEvent.click(screen.getByRole("radio", { name: label }));

        await saveAndResolve(environment, (vars) => {
          expect(vars).toMatchObject({ input: { rating: expectedRating } });
        });
      },
    );
  });

  // -------------------------------------------------------------------------
  // 再オープン時の初期値
  // -------------------------------------------------------------------------

  it("モーダルを閉じて再オープンすると、fragment の値が反映される", async () => {
    const { environment } = renderUpdateArtworkModal();
    resolveArtworkQuery(environment, { title: "既存のタイトル" });

    await openModal();
    await screen.findByText("神絵の情報編集");
    // 先頭がモーダルを閉じるボタンで、残りはタグの削除ボタン
    await userEvent.click(screen.getAllByRole("button", { name: "Close" })[0]);
    await waitFor(() =>
      expect(screen.queryByText("神絵の情報編集")).not.toBeInTheDocument(),
    );

    // 再オープン時はフラグメントの値がフォームに反映されている
    await openModal();
    const titleInput = await screen.findByRole("textbox", { name: /タイトル/ });
    expect(titleInput).toHaveValue("既存のタイトル");
  });

  it("既存タグを持つ作品を再オープンすると tags に反映されて mutation に含まれる", async () => {
    const { environment } = renderUpdateArtworkModal();
    resolveArtworkQuery(environment, {
      tags: {
        edges: [{ node: { name: "既存タグ" } }],
      },
    });

    await openModal();
    await screen.findByText("神絵の情報編集");
    // 先頭がモーダルを閉じるボタンで、残りはタグの削除ボタン
    await userEvent.click(screen.getAllByRole("button", { name: "Close" })[0]);
    await waitFor(() =>
      expect(screen.queryByText("神絵の情報編集")).not.toBeInTheDocument(),
    );

    // 再オープンして保存する
    await openModal();
    await screen.findByText("神絵の情報編集");

    await saveAndResolve(environment, (vars) => {
      expect(vars).toMatchObject({ input: { tags: ["既存タグ"] } });
    });
  });

  // -------------------------------------------------------------------------
  // 画像の差し替え
  // -------------------------------------------------------------------------

  describe("画像の差し替え", () => {
    const illusts = {
      edges: [1, 2].map((n) => ({
        node: { id: btoa(`Illust:${n}`), thumbnailUrl: `/thumbnail/${n}.png` },
      })),
    };
    const file = new File(["dummy"], "new.png", { type: "image/png" });

    it("選択した画像だけが illustReplacements と uploadables に含まれる", async () => {
      const { environment } = renderUpdateArtworkModal();
      resolveArtworkQuery(environment, { illusts });
      const executeMutation = vi.spyOn(environment, "executeMutation");

      await openModal();
      await userEvent.upload(
        screen.getByLabelText("2枚目の画像を差し替える"),
        file,
      );

      await saveAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: {
            illustReplacements: [{ illustId: btoa("Illust:2"), file: null }],
          },
        });
      });
      expect(executeMutation.mock.calls[0][0].uploadables).toEqual({
        "variables.input.illustReplacements.0.file": file,
      });
      await waitFor(() =>
        expect(screen.queryByText("神絵の情報編集")).not.toBeInTheDocument(),
      );
    });

    it("画像を選び直すと、最後に選んだ画像が送信される", async () => {
      const { environment } = renderUpdateArtworkModal();
      resolveArtworkQuery(environment, { illusts });
      const executeMutation = vi.spyOn(environment, "executeMutation");
      const another = new File(["dummy"], "another.png", { type: "image/png" });

      await openModal();
      const input = screen.getByLabelText("1枚目の画像を差し替える");
      await userEvent.upload(input, file);
      await userEvent.upload(input, another);

      await saveAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: {
            illustReplacements: [{ illustId: btoa("Illust:1"), file: null }],
          },
        });
      });
      expect(
        executeMutation.mock.calls[0][0].uploadables![
          "variables.input.illustReplacements.0.file"
        ],
      ).toBe(another);
    });

    it("差し替えを取り消すと illustReplacements に含まれない", async () => {
      const { environment } = renderUpdateArtworkModal();
      resolveArtworkQuery(environment, { illusts });

      await openModal();
      await userEvent.upload(
        screen.getByLabelText("1枚目の画像を差し替える"),
        file,
      );
      await userEvent.click(
        screen.getByRole("button", {
          name: "1枚目の画像の差し替えを取り消す",
        }),
      );

      await saveAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({ input: { illustReplacements: [] } });
      });
    });

    it("更新に失敗するとエラーが表示され、モーダルは開いたままになる", async () => {
      const { environment } = renderUpdateArtworkModal();
      resolveArtworkQuery(environment, { illusts });

      await openModal();
      await userEvent.click(screen.getByRole("button", { name: "保存する" }));
      act(() => {
        const mutation = environment.mock.findOperation(
          (op) => op.request.node.params.operationKind === "mutation",
        );
        environment.mock.reject(mutation, new Error("更新に失敗しました"));
      });

      expect(await screen.findByText("更新に失敗しました")).toBeInTheDocument();
      expect(screen.getByText("神絵の情報編集")).toBeInTheDocument();
      expect(screen.getByRole("button", { name: "保存する" })).toBeEnabled();
    });
  });
});
