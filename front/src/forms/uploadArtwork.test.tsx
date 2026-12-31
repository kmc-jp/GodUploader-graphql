import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import { currentPath, renderRoute } from "../test/renderRoute";

const uploadArtwork = async (warnings: string[]) => {
  const { resolveMutation } = renderRoute("/artwork/new", {
    Account: () => ({ kmcid: "testuser" }),
  });
  await screen.findByText("画像のアップロード");
  await userEvent.upload(
    document.querySelector<HTMLInputElement>("input#file")!,
    new File(["(binary)"], "test.png", { type: "image/png" }),
  );
  await userEvent.type(
    screen.getByRole("textbox", { name: /タイトル/ }),
    "テスト作品",
  );
  await userEvent.click(screen.getByRole("radio", { name: "全年齢" }));
  await userEvent.click(
    screen.getByRole("button", { name: "アップロードする" }),
  );
  await resolveMutation({
    UploadArtworkPayload: () => ({ artwork: { id: "new-artwork" }, warnings }),
  });
  // 作品詳細ページは遅延読み込みされるので、初回は遷移に時間がかかる
  await waitFor(() => expect(currentPath()).toBe("/artwork/new-artwork"), {
    timeout: 8000,
  });
};

describe("投稿後の警告", { timeout: 15000 }, () => {
  it("警告があると、作品詳細ページに遷移した後に表示され、閉じられる", async () => {
    await uploadArtwork(["警告1", "警告2"]);

    const alert = within(await screen.findByRole("alert"));
    expect(
      alert.getByText("作品を投稿しましたが、一部の処理に失敗しました"),
    ).toBeInTheDocument();
    expect(
      alert.getAllByRole("listitem").map((item) => item.textContent),
    ).toEqual(["警告1", "警告2"]);

    await userEvent.click(alert.getByRole("button", { name: "警告を閉じる" }));
    await waitFor(() =>
      expect(screen.queryByRole("alert")).not.toBeInTheDocument(),
    );
  });

  it("警告がなければ何も表示されない", async () => {
    await uploadArtwork([]);

    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });
});
