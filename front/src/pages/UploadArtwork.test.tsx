import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import React, { Suspense } from "react";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { UploadArtwork } from "./UploadArtwork";

// ---------------------------------------------------------------------------
// フィクスチャ
// ---------------------------------------------------------------------------

const SINGLE_CHANNEL = [{ id: "C039TN7Q1", name: "graphics" }];

const TWO_CHANNELS = [
  { id: "C039TN7Q1", name: "graphics" },
  { id: "C039TN7Q2", name: "general" },
];

// ---------------------------------------------------------------------------
// ヘルパー
// ---------------------------------------------------------------------------

const renderUploadArtwork = (
  channels: Array<{ id: string; name: string }> = SINGLE_CHANNEL,
) => {
  const environment = createMockEnvironment();

  // SlackChannelInputQuery 以外のクエリは自動解決する。
  // SlackChannelInputQuery はペンディングのままにしておき、各テストが
  // 適切なタイミング（ChannelRows マウント前）で明示的に解決する。
  // これにより、usePreloadedQuery がオブザーバブルの emit より後に
  // サブスクライブするレースコンディションを回避できる。
  environment.mock.queueOperationResolver((operation) => {
    if (operation.request.node.params.name === "SlackChannelInputQuery") {
      return null;
    }
    return MockPayloadGenerator.generate(operation, {
      Account: () => ({ kmcid: "testuser" }),
    });
  });

  render(
    <MemoryRouter>
      <RelayEnvironmentProvider environment={environment}>
        <Suspense fallback={<div>Loading...</div>}>
          <UploadArtwork />
        </Suspense>
      </RelayEnvironmentProvider>
    </MemoryRouter>,
  );

  return { environment, channels };
};

/**
 * ペンディング中の SlackChannelInputQuery を解決して ChannelRows を描画可能にする。
 * setupForm() の後、Slack 通知チェックボックスを有効にする前に呼ぶこと。
 * こうすることで usePreloadedQuery が初めて読み取るときに
 * Relay ストアにデータが存在する状態になる。
 */
const resolveSlackChannels = (
  environment: ReturnType<typeof createMockEnvironment>,
  channels: Array<{ id: string; name: string }>,
) => {
  act(() => {
    environment.mock.resolveMostRecentOperation(() => ({
      data: { allSlackChannels: channels },
    }));
  });
};

/** 非表示のファイル入力にファイルを添付する。 */
const attachFile = (file: File) => {
  const input = document.getElementById("file") as HTMLInputElement;
  fireEvent.change(input, { target: { files: [file] } });
};

const makeImageFile = (name = "test.png") =>
  new File(["(binary)"], name, { type: "image/png" });

/**
 * フォームの読み込み（Suspense 解決）を待ち、ファイル添付・タイトル入力・
 * 年齢制限選択を行う。送信に最低限必要な操作をまとめたヘルパー。
 */
const setupForm = async ({
  title = "テスト作品",
  ageRestriction = "全年齢",
}: {
  title?: string;
  ageRestriction?: string;
} = {}) => {
  await screen.findByRole("button", { name: "アップロードする" });
  attachFile(makeImageFile());
  await userEvent.type(
    screen.getByRole("textbox", { name: /タイトル/ }),
    title,
  );
  await userEvent.click(screen.getByRole("radio", { name: ageRestriction }));
};

/**
 * 送信ボタンをクリックし、ミューテーションがキューに積まれるのを待ってから
 * 解決する。コールバック内で mutation の変数をアサートできる。
 */
const submitAndResolve = async (
  environment: ReturnType<typeof createMockEnvironment>,
  assertVariables: (variables: Record<string, unknown>) => void,
) => {
  await userEvent.click(
    screen.getByRole("button", { name: "アップロードする" }),
  );
  await waitFor(() =>
    expect(environment.mock.getAllOperations().length).toBeGreaterThan(0),
  );
  act(() => {
    environment.mock.resolveMostRecentOperation((operation) => {
      assertVariables(operation.request.variables as Record<string, unknown>);
      return MockPayloadGenerator.generate(operation);
    });
  });
};

// ---------------------------------------------------------------------------
// テスト
// ---------------------------------------------------------------------------

describe("UploadArtwork", () => {
  it("ファイルが選択されていない場合、送信ボタンが無効", async () => {
    renderUploadArtwork();
    const button = await screen.findByRole("button", {
      name: "アップロードする",
    });
    expect(button).toBeDisabled();
  });

  it("添付ファイルが mutation の uploadables に含まれる", async () => {
    const { environment } = renderUploadArtwork();

    const executeMutationSpy = vi.spyOn(environment, "executeMutation");

    await screen.findByRole("button", { name: "アップロードする" });
    const file = makeImageFile("artwork.png");
    attachFile(file);
    await userEvent.type(
      screen.getByRole("textbox", { name: /タイトル/ }),
      "テスト作品",
    );
    await userEvent.click(screen.getByRole("radio", { name: "全年齢" }));

    await userEvent.click(
      screen.getByRole("button", { name: "アップロードする" }),
    );

    expect(executeMutationSpy).toHaveBeenCalledWith(
      expect.objectContaining({
        uploadables: {
          "variables.input.files.0": file,
        },
      }),
    );
  });

  it("ファイル添付・フォーム入力後に送信すると UploadArtworkMutation が正しい変数で呼ばれる", async () => {
    const { environment } = renderUploadArtwork();
    await setupForm();
    await userEvent.type(
      screen.getByRole("textbox", { name: /キャプション/ }),
      "テストキャプション",
    );

    await submitAndResolve(environment, (vars) => {
      expect(vars).toMatchObject({
        input: {
          title: "テスト作品",
          caption: "テストキャプション",
          rating: "safe",
          tags: [],
          files: [null],
          shareOption: "NONE",
          twitterShareOption: { share: false },
          channelIds: ["C039TN7Q1"],
        },
        connections: [],
      });
    });
  });

  it("タグを追加すると mutation の tags に反映される", async () => {
    const { environment } = renderUploadArtwork();
    await setupForm();

    const tagsInput = document.getElementById("tags") as HTMLInputElement;
    await userEvent.type(tagsInput, "風景{Enter}");

    await submitAndResolve(environment, (vars) => {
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
        const { environment } = renderUploadArtwork();
        await setupForm({ ageRestriction: label });

        await submitAndResolve(environment, (vars) => {
          expect(vars).toMatchObject({ input: { rating: expectedRating } });
        });
      },
    );

    it.each(["R-18", "R-18G"])(
      "「%s」選択時は Twitter チェックボックスが無効になり警告メッセージが表示される",
      async (label) => {
        renderUploadArtwork();
        await screen.findByRole("button", { name: "アップロードする" });

        await userEvent.click(screen.getByRole("radio", { name: label }));

        // Twitter チェックボックスが無効になる
        expect(
          screen.getByRole("checkbox", { name: /Twitterにも投稿する/ }),
        ).toBeDisabled();

        // 警告メッセージが表示される
        expect(
          screen.getByText(
            "年齢制限のある作品をTwitterに共有することはできません",
          ),
        ).toBeInTheDocument();
      },
    );

    it("全年齢に切り替えると Twitter チェックボックスが有効になる", async () => {
      renderUploadArtwork();
      await screen.findByRole("button", { name: "アップロードする" });

      // まず R-18 を選択
      await userEvent.click(screen.getByRole("radio", { name: "R-18" }));
      expect(
        screen.getByRole("checkbox", { name: /Twitterにも投稿する/ }),
      ).toBeDisabled();

      // 全年齢に戻す
      await userEvent.click(screen.getByRole("radio", { name: "全年齢" }));
      expect(
        screen.getByRole("checkbox", { name: /Twitterにも投稿する/ }),
      ).not.toBeDisabled();

      // 警告メッセージが消える
      expect(
        screen.queryByText(
          "年齢制限のある作品をTwitterに共有することはできません",
        ),
      ).not.toBeInTheDocument();
    });
  });

  // -------------------------------------------------------------------------
  // Slack チャンネル
  // -------------------------------------------------------------------------

  describe("Slack チャンネル", () => {
    it("Slack通知オン・デフォルト設定（サムネイルあり）で shareOption が SHARE_TO_SLACK_WITH_IMAGE になる", async () => {
      const { environment } = renderUploadArtwork();
      await setupForm();

      await userEvent.click(
        screen.getByRole("checkbox", { name: /Slackに通知する/ }),
      );

      await submitAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: { shareOption: "SHARE_TO_SLACK_WITH_IMAGE" },
        });
      });
    });

    it("Slack通知オンでサムネイルのチェックを外すと shareOption が SHARE_TO_SLACK になる", async () => {
      const { environment } = renderUploadArtwork();
      await setupForm();

      await userEvent.click(
        screen.getByRole("checkbox", { name: /Slackに通知する/ }),
      );

      // Slack 有効時はサムネイルチェックボックスが活性化するので外す
      const thumbnailCheckbox = screen.getByRole("checkbox", {
        name: /サムネイルを表示する/,
      });
      expect(thumbnailCheckbox).not.toBeDisabled();
      await userEvent.click(thumbnailCheckbox);

      await submitAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: { shareOption: "SHARE_TO_SLACK" },
        });
      });
    });

    it("Slack通知がオフのときサムネイルチェックボックスは無効", async () => {
      renderUploadArtwork();
      await screen.findByRole("button", { name: "アップロードする" });

      expect(
        screen.getByRole("checkbox", { name: /サムネイルを表示する/ }),
      ).toBeDisabled();
    });

    it("複数の Slack チャンネルを指定して送信できる", async () => {
      const { environment, channels } = renderUploadArtwork(TWO_CHANNELS);
      await setupForm();

      // Slack を有効にする前にクエリを解決しておく。
      // こうすることで ChannelRows が最初に描画されたとき
      // usePreloadedQuery がストアからデータを読み取れる。
      resolveSlackChannels(environment, channels);

      await userEvent.click(
        screen.getByRole("checkbox", { name: /Slackに通知する/ }),
      );

      // 2つ目のチャンネル行を追加する
      await userEvent.click(
        await screen.findByRole("button", { name: "チャンネルを追加" }),
      );

      // 2つ目の <select> には "general" のみが選択肢として表示される（graphics は使用済み）
      const selects = document.querySelectorAll("select");
      expect(selects).toHaveLength(2);
      fireEvent.change(selects[1], { target: { value: "C039TN7Q2" } });

      await submitAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: { channelIds: ["C039TN7Q1", "C039TN7Q2"] },
        });
      });
    });

    it("チャンネルを追加したあと削除して送信できる", async () => {
      const { environment, channels } = renderUploadArtwork(TWO_CHANNELS);
      await setupForm();

      // Slack を有効にする前にクエリを解決して ChannelRows がストアを読めるようにする
      resolveSlackChannels(environment, channels);

      await userEvent.click(
        screen.getByRole("checkbox", { name: /Slackに通知する/ }),
      );

      // 2つ目のチャンネルを追加して選択する
      await userEvent.click(
        await screen.findByRole("button", { name: "チャンネルを追加" }),
      );
      const selects = document.querySelectorAll("select");
      fireEvent.change(selects[1], { target: { value: "C039TN7Q2" } });

      // 削除ボタンが2つ表示される
      const deleteBtns = screen.getAllByRole("button", {
        name: "チャンネルを削除",
      });
      expect(deleteBtns).toHaveLength(2);

      // 2つ目のチャンネルを削除する
      await userEvent.click(deleteBtns[1]);

      // チャンネル行が1つに戻り削除ボタンも消える
      expect(
        screen.queryAllByRole("button", { name: "チャンネルを削除" }),
      ).toHaveLength(0);

      await submitAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: { channelIds: ["C039TN7Q1"] },
        });
      });
    });

    it("Slack チャンネルは10個まで追加できる", async () => {
      const { environment, channels } = renderUploadArtwork(
        Array.from({ length: 12 }, (_, i) => ({
          id: i === 0 ? "C039TN7Q1" : `C${i}`,
          name: `channel${i}`,
        })),
      );
      await setupForm();
      resolveSlackChannels(environment, channels);

      await userEvent.click(
        screen.getByRole("checkbox", { name: /Slackに通知する/ }),
      );

      const addButton = await screen.findByRole("button", {
        name: "チャンネルを追加",
      });
      for (let i = 1; i < 10; i++) {
        expect(addButton).toBeEnabled();
        await userEvent.click(addButton);
      }

      expect(document.querySelectorAll("select")).toHaveLength(10);
      expect(addButton).toBeDisabled();
    });
  });

  // -------------------------------------------------------------------------
  // 画像の追加・削除
  // -------------------------------------------------------------------------

  describe("画像", () => {
    const deleteButtons = () =>
      screen.getAllByRole("button", { name: "この画像を削除する" });

    it("画像を追加・削除すると、残った画像だけが順番どおりに送信される", async () => {
      const { environment } = renderUploadArtwork();
      const executeMutation = vi.spyOn(environment, "executeMutation");
      await setupForm(); // 1枚目
      const [second, third, fourth] = ["2.png", "3.png", "4.png"].map((name) =>
        makeImageFile(name),
      );
      fireEvent.change(document.getElementById("file")!, {
        target: { files: [second, third] },
      });
      attachFile(fourth);
      expect(deleteButtons()).toHaveLength(4);

      await userEvent.click(deleteButtons()[2]);
      await userEvent.click(deleteButtons()[0]);
      expect(deleteButtons()).toHaveLength(2);

      await submitAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({ input: { files: [null, null] } });
      });
      const { uploadables } = executeMutation.mock.calls[0][0];
      expect(Object.keys(uploadables!)).toHaveLength(2);
      expect(uploadables!["variables.input.files.0"]).toBe(second);
      expect(uploadables!["variables.input.files.1"]).toBe(fourth);
    });

    it("全ての画像を削除すると送信できなくなる", async () => {
      renderUploadArtwork();
      await setupForm();
      const submit = screen.getByRole("button", { name: "アップロードする" });
      expect(submit).toBeEnabled();
      await userEvent.click(deleteButtons()[0]);
      expect(submit).toBeDisabled();
    });

    it("合計サイズが上限を超えると送信できず、減らすと送信できる", async () => {
      renderUploadArtwork();
      await setupForm();
      const submit = screen.getByRole("button", { name: "アップロードする" });
      const message = "アップロードするファイルのサイズが大きすぎます";
      const large = makeImageFile("large.png");
      Object.defineProperty(large, "size", { value: 38 * 1024 * 1024 });

      attachFile(large);
      expect(screen.getByText(message)).toBeInTheDocument();
      expect(submit).toBeDisabled();

      await userEvent.click(deleteButtons()[1]);
      expect(screen.queryByText(message)).not.toBeInTheDocument();
      expect(submit).toBeEnabled();
    });
  });

  // -------------------------------------------------------------------------
  // 必須項目
  // -------------------------------------------------------------------------

  it("タイトルか年齢制限が未入力のときは送信できない", async () => {
    const { environment } = renderUploadArtwork();
    const executeMutation = vi.spyOn(environment, "executeMutation");
    const submit = await screen.findByRole("button", {
      name: "アップロードする",
    });
    attachFile(makeImageFile());

    const title = screen.getByRole("textbox", { name: /タイトル/ });
    await userEvent.type(title, "テスト作品");
    await userEvent.click(submit);
    expect(executeMutation).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("radio", { name: "全年齢" }));
    await userEvent.clear(title);
    await userEvent.click(submit);
    expect(executeMutation).not.toHaveBeenCalled();

    await userEvent.type(title, "テスト作品");
    await userEvent.click(submit);
    await waitFor(() => expect(executeMutation).toHaveBeenCalledTimes(1));
  });

  // -------------------------------------------------------------------------
  // タグ
  // -------------------------------------------------------------------------

  it("タグを削除ボタンと Backspace で取り消せる", async () => {
    const { environment } = renderUploadArtwork();
    await setupForm();
    const tagsInput = document.getElementById("tags") as HTMLInputElement;
    await userEvent.type(tagsInput, "風景{Enter}夜{Enter}海{Enter}");

    await userEvent.click(
      screen.getAllByRole("button", { name: "Close" })[0], // 風景
    );
    // 最後のタグが入力欄に戻り、書き直せる
    await userEvent.type(tagsInput, "{Backspace}");
    expect(tagsInput).toHaveValue("海");
    await userEvent.type(tagsInput, "辺{Enter}");
    expect(tagsInput).toHaveValue("");

    await submitAndResolve(environment, (vars) => {
      expect(vars).toMatchObject({ input: { tags: ["夜", "海辺"] } });
    });
  });

  // -------------------------------------------------------------------------
  // Twitter
  // -------------------------------------------------------------------------

  describe("Twitter", () => {
    const checkTwitter = () =>
      userEvent.click(
        screen.getByRole("checkbox", { name: /Twitterにも投稿する/ }),
      );
    const nameInput = () =>
      document.getElementById("twitter_name") as HTMLInputElement;

    it("ユーザー名の初期値は自分の KMCID で、変更して送信できる", async () => {
      const { environment } = renderUploadArtwork();
      await setupForm();
      expect(nameInput()).not.toBeInTheDocument();
      await checkTwitter();
      expect(nameInput()).toHaveValue("testuser");

      await userEvent.clear(nameInput());
      await userEvent.type(nameInput(), "別名");
      // 隠してから再び表示しても、入力した値は残る
      await checkTwitter();
      await checkTwitter();
      expect(nameInput()).toHaveValue("別名");

      await submitAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: { twitterShareOption: { share: true, username: "別名" } },
        });
      });
    });

    it("チェックした後に年齢制限を付けると、共有しない設定で送信される", async () => {
      const { environment } = renderUploadArtwork();
      await setupForm();
      await checkTwitter();
      await userEvent.click(screen.getByRole("radio", { name: "R-18" }));
      expect(
        screen.getByRole("checkbox", { name: /Twitterにも投稿する/ }),
      ).not.toBeChecked();

      await submitAndResolve(environment, (vars) => {
        expect(vars).toMatchObject({
          input: { rating: "r_18", twitterShareOption: { share: false } },
        });
      });
    });
  });

  // -------------------------------------------------------------------------
  // Slack チャンネルの組み合わせ
  // -------------------------------------------------------------------------

  it("先頭の Slack チャンネルを削除しても、残りの選択は保たれ、未選択の行は送信されない", async () => {
    const { environment, channels } = renderUploadArtwork([
      ...TWO_CHANNELS,
      { id: "C039TN7Q3", name: "random" },
    ]);
    await setupForm();
    resolveSlackChannels(environment, channels);
    const checkbox = screen.getByRole("checkbox", { name: /Slackに通知する/ });
    await userEvent.click(checkbox);
    const add = await screen.findByRole("button", { name: "チャンネルを追加" });
    await userEvent.click(add);
    await userEvent.click(add);
    const selects = () => Array.from(document.querySelectorAll("select"));
    fireEvent.change(selects()[1], { target: { value: "C039TN7Q3" } });

    await userEvent.click(
      screen.getAllByRole("button", { name: "チャンネルを削除" })[0],
    );
    expect(selects().map(({ value }) => value)).toEqual(["C039TN7Q3", ""]);

    // 通知を切り替えても選択は残る
    await userEvent.click(checkbox);
    await userEvent.click(checkbox);
    await waitFor(() =>
      expect(selects().map(({ value }) => value)).toEqual(["C039TN7Q3", ""]),
    );

    await submitAndResolve(environment, (vars) => {
      expect(vars).toMatchObject({ input: { channelIds: ["C039TN7Q3"] } });
    });
  });

  // -------------------------------------------------------------------------
  // 送信中・エラー
  // -------------------------------------------------------------------------

  it("送信中はボタンが無効になり、失敗するとエラーを表示して同じ内容で送信し直せる", async () => {
    const { environment } = renderUploadArtwork();
    const executeMutation = vi.spyOn(environment, "executeMutation");
    await setupForm();
    await userEvent.click(
      screen.getByRole("button", { name: "アップロードする" }),
    );
    await waitFor(() => expect(executeMutation).toHaveBeenCalledTimes(1));
    expect(
      screen.getByRole("button", { name: /アップロード中/ }),
    ).toBeDisabled();

    await act(async () => {
      const mutation = environment.mock.findOperation(
        (op) => op.request.node.params.operationKind === "mutation",
      );
      environment.mock.resolve(mutation, {
        ...MockPayloadGenerator.generate(mutation),
        errors: [{ message: "エラー1" }, { message: "エラー2" }],
      } as Parameters<typeof environment.mock.resolve>[1]);
    });
    expect(await screen.findByText("エラー1")).toBeInTheDocument();
    expect(screen.getByText("エラー2")).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: /タイトル/ })).toHaveValue(
      "テスト作品",
    );

    await userEvent.click(
      screen.getByRole("button", { name: "アップロードする" }),
    );
    await waitFor(() => expect(executeMutation).toHaveBeenCalledTimes(2));
    const [first, second] = executeMutation.mock.calls.map(
      ([config]) => config,
    );
    expect(second.operation.request.variables).toEqual(
      first.operation.request.variables,
    );
    expect(second.uploadables!["variables.input.files.0"]).toBe(
      first.uploadables!["variables.input.files.0"],
    );
  });
});
