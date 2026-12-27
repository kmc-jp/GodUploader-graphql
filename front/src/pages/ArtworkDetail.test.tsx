import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { renderRoute } from "../test/renderRoute";

const ARTWORK = {
  __typename: "Artwork",
  id: "artwork1",
  artworkId: "artwork1", // ArtworkComment_comments が id に付けている別名
  title: "元のタイトル",
  caption: "元のキャプション",
  rating: "r_18",
  editable: true,
  createdAt: "2026-01-01T00:00:00",
  previousArtwork: null,
  nextArtwork: null,
  illusts: { edges: [] },
  likes: { edges: [] },
  comments: { edges: [] },
  tags: {
    edges: [
      { node: { id: "tag1", name: "風景" } },
      { node: { id: "tag2", name: "夜" } },
    ],
  },
};

const renderArtworkPage = () =>
  renderRoute("/artwork/artwork1", {
    Query: () => ({ artworkWithBidirectional: ARTWORK }),
  });

describe("コメントの投稿", () => {
  const findInput = async () => {
    await screen.findByRole("button", { name: "コメントする" });
    return document.getElementById("text") as HTMLInputElement;
  };

  it("投稿すると入力欄が空になり、送信中はスピナーが表示される", async () => {
    const { waitForInput, resolveMutation } = renderArtworkPage();
    const input = await findInput();
    await userEvent.type(input, "すてき{Enter}");

    expect(await waitForInput()).toEqual({
      artworkId: "artwork1",
      text: "すてき",
    });
    expect(input).toHaveValue("");
    expect(screen.getByRole("status")).toBeInTheDocument();

    await resolveMutation();
    await waitFor(() =>
      expect(screen.queryByRole("status")).not.toBeInTheDocument(),
    );
    expect(input).toHaveValue("");
  });

  it("空のコメントは投稿できない", async () => {
    const { executeMutation } = renderArtworkPage();
    await findInput();
    await userEvent.click(screen.getByRole("button", { name: "コメントする" }));
    expect(executeMutation).not.toHaveBeenCalled();
  });

  it.each(["resolveMutationWithErrors", "rejectMutation"] as const)(
    "失敗するとコメントが入力欄に戻り、投稿し直すとエラーが消える (%s)",
    async (fail) => {
      const page = renderArtworkPage();
      const input = await findInput();
      await userEvent.type(input, "すてき{Enter}");
      await page[fail]("長すぎます");

      expect(await screen.findByText("長すぎます")).toBeInTheDocument();
      expect(input).toHaveValue("すてき");

      await userEvent.type(input, "！{Enter}");
      expect(await page.waitForInput()).toMatchObject({ text: "すてき！" });
      expect(screen.queryByText("長すぎます")).not.toBeInTheDocument();
    },
  );

  it("失敗したときに次のコメントを書き始めていたら、上書きしない", async () => {
    const { waitForInput, rejectMutation } = renderArtworkPage();
    const input = await findInput();
    await userEvent.type(input, "すてき{Enter}");
    await waitForInput();
    await userEvent.type(input, "次の");
    await rejectMutation("失敗しました");

    expect(await screen.findByText("失敗しました")).toBeInTheDocument();
    expect(input).toHaveValue("次の");
  });
});

describe("作品情報の編集", () => {
  const openModal = async () => {
    await userEvent.click(
      await screen.findByRole("button", { name: "情報の編集" }),
    );
    return within(await screen.findByRole("dialog"));
  };
  const tagsIn = (dialog: Awaited<ReturnType<typeof openModal>>) =>
    dialog.queryAllByRole("listitem").map((item) => item.textContent);

  it("最初に開いたときから、今の作品情報が入力されている", async () => {
    const { waitForInput } = renderArtworkPage();
    const dialog = await openModal();

    expect(dialog.getByRole("textbox", { name: /タイトル/ })).toHaveValue(
      "元のタイトル",
    );
    expect(dialog.getByRole("textbox", { name: /キャプション/ })).toHaveValue(
      "元のキャプション",
    );
    expect(dialog.getByRole("radio", { name: "R-18" })).toBeChecked();
    expect(tagsIn(dialog)).toEqual(["#風景", "#夜"]);

    await userEvent.click(dialog.getByRole("button", { name: "保存する" }));
    expect(await waitForInput()).toEqual({
      id: "artwork1",
      title: "元のタイトル",
      caption: "元のキャプション",
      rating: "r_18",
      tags: ["風景", "夜"],
      illustReplacements: [],
    });
  });

  it("保存せずに閉じると、入力した内容は全て破棄される", async () => {
    renderArtworkPage();
    let dialog = await openModal();
    await userEvent.type(
      dialog.getByRole("textbox", { name: /タイトル/ }),
      "2",
    );
    await userEvent.type(
      dialog.getByRole("textbox", { name: /キャプション/ }),
      "2",
    );
    await userEvent.click(dialog.getByRole("radio", { name: "全年齢" }));
    await userEvent.click(
      within(dialog.getAllByRole("listitem")[0]).getByRole("button"),
    );
    expect(tagsIn(dialog)).toEqual(["#夜"]);

    // 先頭がモーダルを閉じるボタンで、残りはタグの削除ボタン
    await userEvent.click(dialog.getAllByRole("button", { name: "Close" })[0]);
    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );

    dialog = await openModal();
    expect(dialog.getByRole("textbox", { name: /タイトル/ })).toHaveValue(
      "元のタイトル",
    );
    expect(dialog.getByRole("textbox", { name: /キャプション/ })).toHaveValue(
      "元のキャプション",
    );
    expect(dialog.getByRole("radio", { name: "R-18" })).toBeChecked();
    expect(tagsIn(dialog)).toEqual(["#風景", "#夜"]);
  });

  it("保存中は送信ボタンが無効になり、モーダルを閉じられない", async () => {
    const { waitForInput, resolveMutation } = renderArtworkPage();
    const dialog = await openModal();
    await userEvent.click(dialog.getByRole("button", { name: "保存する" }));
    await waitForInput();

    expect(dialog.getByRole("button", { name: /保存中/ })).toBeDisabled();
    await userEvent.click(dialog.getAllByRole("button", { name: "Close" })[0]);
    expect(screen.getByRole("dialog")).toHaveClass("show");

    await resolveMutation({ Artwork: () => ARTWORK });
    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
  });
});
