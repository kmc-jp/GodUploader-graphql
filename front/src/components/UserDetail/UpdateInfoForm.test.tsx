import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { renderRoute } from "../../test/renderRoute";

const renderUserPage = () =>
  renderRoute("/users/testuser", {
    Account: () => ({
      id: "account1",
      kmcid: "testuser",
      name: "元の名前",
      isYou: true,
    }),
    ArtworkConnection: () => ({ edges: [] }),
  });

const openModal = async () => {
  await userEvent.click(
    await screen.findByRole("button", { name: "情報の編集" }),
  );
  return screen.findByRole("textbox", { name: /表示名/ });
};

const waitForClose = () =>
  waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());

const save = () =>
  userEvent.click(screen.getByRole("button", { name: "保存する" }));

describe("UpdateAccountModal", () => {
  it("表示名を変更でき、開き直すと変更後の表示名が入力されている", async () => {
    const { waitForInput, resolveMutation } = renderUserPage();
    const input = await openModal();
    expect(input).toHaveValue("元の名前");
    expect(screen.getByRole("textbox", { name: "KMC-ID" })).toHaveValue(
      "testuser",
    );

    await userEvent.clear(input);
    await userEvent.type(input, "新しい 名前");
    await save();

    expect(await waitForInput()).toEqual({ name: "新しい 名前" });
    await resolveMutation({
      Account: () => ({
        id: "account1",
        kmcid: "testuser",
        name: "新しい 名前",
      }),
    });
    await waitForClose();
    expect(
      screen.getByRole("heading", { name: "新しい 名前の作品置場" }),
    ).toBeInTheDocument();
    expect(await openModal()).toHaveValue("新しい 名前");
  });

  it("表示名が空のときは送信できない", async () => {
    const { executeMutation } = renderUserPage();
    await userEvent.clear(await openModal());
    await save();
    expect(executeMutation).not.toHaveBeenCalled();
  });

  it.each(["resolveMutationWithErrors", "rejectMutation"] as const)(
    "失敗するとエラーを表示し、閉じると入力とエラーが破棄される (%s)",
    async (fail) => {
      const page = renderUserPage();
      const input = await openModal();
      await userEvent.type(input, "2");
      await save();
      await page[fail]("長すぎます");

      expect(await screen.findByText("長すぎます")).toBeInTheDocument();
      expect(input).toHaveValue("元の名前2");

      await userEvent.click(screen.getByRole("button", { name: "Close" }));
      await waitForClose();
      expect(await openModal()).toHaveValue("元の名前");
      expect(screen.queryByText("長すぎます")).not.toBeInTheDocument();
    },
  );
});
