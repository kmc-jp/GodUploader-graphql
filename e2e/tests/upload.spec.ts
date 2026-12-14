import { expect, test, uniqueSuffix } from "../helpers/fixtures";

test.describe("作品のアップロード", () => {
  test("アップロードすると作品詳細ページに遷移し、内容が表示される", async ({
    page,
    kmcid,
    uploadArtwork,
  }) => {
    const suffix = uniqueSuffix();
    const title = `E2Eテスト作品 ${suffix}`;
    const tag = `e2eタグ${suffix}`;

    await uploadArtwork({
      title,
      caption: "E2Eテストのキャプションです",
      tags: [tag],
    });

    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(page.getByText("E2Eテストのキャプションです")).toBeVisible();
    await expect(page.getByRole("link", { name: `#${tag}` })).toBeVisible();
    await expect(page.getByRole("link", { name: kmcid }).first()).toBeVisible();
  });
});
