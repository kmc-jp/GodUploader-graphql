import { expect, test, uniqueSuffix } from "../helpers/fixtures";
import { seedArtwork } from "../helpers/seed";

test.describe("ユーザー情報の編集", () => {
  test("表示名を変更でき、リロード後も反映されている", async ({
    page,
    kmcid,
    baseURL,
  }) => {
    // 作品の投稿者としての表示名も更新されることを確認するため、作品を投稿しておく
    await seedArtwork(page.request, baseURL!, {
      title: `表示名の変更 ${uniqueSuffix()}`,
    });
    const newName = `新しい表示名 ${uniqueSuffix()}`;

    await page.goto(`/users/${kmcid}`);
    await expect(
      page.getByRole("heading", { name: `${kmcid}の作品置場` }),
    ).toBeVisible();

    await page.getByRole("button", { name: "情報の編集" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel(/表示名/).fill(newName);
    await dialog.getByLabel(/表示名/).press("Enter");
    await expect(dialog).toBeHidden();

    const heading = page.getByRole("heading", { name: `${newName}の作品置場` });
    await expect(heading).toBeVisible();

    await page.reload();
    await expect(heading).toBeVisible();
  });

  test("表示名が長すぎるとエラーが表示され、変更されない", async ({
    page,
    kmcid,
  }) => {
    await page.goto(`/users/${kmcid}`);
    await page.getByRole("button", { name: "情報の編集" }).click();
    const dialog = page.getByRole("dialog");
    await dialog.getByLabel(/表示名/).fill("あ".repeat(256));
    await dialog.getByLabel(/表示名/).press("Enter");
    await expect(
      dialog.getByText("表示名は255文字以内で入力してください"),
    ).toBeVisible();

    await page.reload();
    await expect(
      page.getByRole("heading", { name: `${kmcid}の作品置場` }),
    ).toBeVisible();
  });
});
