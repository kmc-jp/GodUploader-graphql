import { expect, test, uniqueSuffix } from "../helpers/fixtures";

test.describe("一覧ページ", () => {
  test("投稿した作品がトップ・タグ・ユーザーページに表示される", async ({
    page,
    kmcid,
    uploadArtwork,
  }) => {
    const suffix = uniqueSuffix();
    const title = `一覧 ${suffix}`;
    const tag = `一覧タグ${suffix}`;
    await uploadArtwork({ title, caption: "一覧ページのテスト", tags: [tag] });
    const artworkPath = new URL(page.url()).pathname;

    const artworkLink = page.getByRole("link", { name: title, exact: true });

    // トップページ
    await page.goto("/");
    await expect(artworkLink).toBeVisible();
    await expect(page.getByRole("link", { name: kmcid })).toBeVisible();

    // タグ一覧 → タグ別作品一覧
    await page.goto("/tags");
    await page.getByRole("link", { name: `#${tag}` }).click();
    await expect(
      page.getByRole("heading", { name: `タグ"${tag}"の絵たち` }),
    ).toBeVisible();
    await expect(artworkLink).toBeVisible();

    // ユーザーページ → 作品詳細
    await page.goto(`/users/${kmcid}`);
    await expect(
      page.getByRole("heading", { name: `${kmcid}の作品置場` }),
    ).toBeVisible();
    await artworkLink.click();
    await expect(page).toHaveURL(artworkPath);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
  });

  test("アップロードした画像が配信される", async ({ page, uploadArtwork }) => {
    await uploadArtwork({ title: `画像配信 ${uniqueSuffix()}` });

    const image = page.locator("img[src*='/public/']").first();
    await expect(image).toBeVisible();
    // 画像が読み込めている (naturalWidth > 0)
    await expect
      .poll(() => image.evaluate((img: HTMLImageElement) => img.naturalWidth))
      .toBeGreaterThan(0);
  });
});
