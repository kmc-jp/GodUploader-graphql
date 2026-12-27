import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { currentPath, renderRoute } from "../../test/renderRoute";

const renderTagPage = () =>
  renderRoute("/tagged_artworks/風景", {
    Tag: () => ({ id: "tag1", name: "風景", editFreezed: false }),
    ArtworkConnection: () => ({ edges: [] }),
  });

const openModal = async () => {
  await userEvent.click(
    await screen.findByRole("button", { name: "情報の編集" }),
  );
  return screen.findByRole("textbox", { name: /タグ名/ });
};

const closeModal = async () => {
  await userEvent.click(screen.getByRole("button", { name: "Close" }));
  await waitFor(() =>
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
  );
};

const save = () =>
  userEvent.click(screen.getByRole("button", { name: "保存する" }));

describe("UpdateTagModal", () => {
  it("今のタグ名が入力されていて、変更すると新しいタグのページに遷移する", async () => {
    const { waitForInput, resolveMutation } = renderTagPage();
    const input = await openModal();
    expect(input).toHaveValue("風景");

    await userEvent.clear(input);
    await userEvent.type(input, "夜景");
    await save();

    expect(await waitForInput()).toEqual({ id: "tag1", name: "夜景" });
    await resolveMutation({ Tag: () => ({ id: "tag1", name: "夜景" }) });
    await waitFor(() => expect(currentPath()).toBe("/tagged_artworks/夜景"));
  });

  it("タグ名の前後の空白は取り除かれ、空白だけでは送信できない", async () => {
    const { executeMutation, waitForInput } = renderTagPage();
    const input = await openModal();

    await userEvent.clear(input);
    await userEvent.type(input, "  ");
    expect(input).toHaveValue("");
    await save();
    expect(executeMutation).not.toHaveBeenCalled();

    await userEvent.type(input, " 夜景 ");
    await save();
    expect(await waitForInput()).toMatchObject({ name: "夜景" });
  });

  it("保存せずに閉じると、入力した内容は破棄される", async () => {
    renderTagPage();
    await userEvent.type(await openModal(), "の絵");
    await closeModal();

    expect(await openModal()).toHaveValue("風景");
  });

  it("エラーが返ってくると、入力を残したまま全て表示する", async () => {
    const { resolveMutationWithErrors } = renderTagPage();
    const input = await openModal();
    await userEvent.type(input, "の絵");
    await save();
    await resolveMutationWithErrors("エラー1", "エラー2");

    expect(await screen.findByText("エラー1")).toBeInTheDocument();
    expect(screen.getByText("エラー2")).toBeInTheDocument();
    expect(input).toHaveValue("風景の絵");
    expect(currentPath()).toBe("/tagged_artworks/風景");
  });
});
