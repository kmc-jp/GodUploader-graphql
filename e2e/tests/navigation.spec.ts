import {
  expect,
  test,
  uniqueSuffix,
  uploadArtwork as uploadArtworkOn,
} from "../helpers/fixtures";
import { seedArtwork } from "../helpers/seed";

/** 作品詳細ページのURL (/artwork/:id) からDB上の作品ID (旧URLの folder_id) を取り出す */
const folderIdFromArtworkURL = (url: string): number => {
  const globalId = decodeURIComponent(new URL(url).pathname.split("/").pop()!);
  const [typename, id] = Buffer.from(globalId, "base64").toString().split(":");
  expect(typename).toBe("Artwork");
  return Number(id);
};

test.describe("ページ遷移", () => {
  test("ヘッダーのリンクから各ページに遷移できる", async ({ page, kmcid }) => {
    await page.goto("/");
    const header = page.getByRole("navigation").first();

    await header.getByRole("link", { name: "アップロード" }).click();
    await expect(page).toHaveURL("/artwork/new");
    await expect(page.getByText("画像のアップロード")).toBeVisible();
    await expect(
      header.getByRole("link", { name: "アップロード" }),
    ).toHaveClass(/active/);

    // マイページはログイン中のユーザーのページにリダイレクトされる
    await header.getByRole("link", { name: "マイページ" }).click();
    await expect(page).toHaveURL(`/users/${kmcid}`);
    await expect(
      page.getByRole("heading", { name: `${kmcid}の作品置場` }),
    ).toBeVisible();

    await header.getByRole("link", { name: "タグ検索" }).click();
    await expect(page).toHaveURL("/tags");
    await expect(
      page.getByRole("heading", { name: "タグまとめ" }),
    ).toBeVisible();

    await header.getByRole("link", { name: /God Illust Uploader/ }).click();
    await expect(page).toHaveURL("/");
    await expect(page.getByRole("heading", { name: "利用者達" })).toBeVisible();
  });

  test("作品詳細ページから同じユーザーの前後の作品に遷移できる", async ({
    page,
    uploadArtwork,
  }) => {
    const suffix = uniqueSuffix();
    const titles = [`1枚目 ${suffix}`, `2枚目 ${suffix}`, `3枚目 ${suffix}`];
    const urls: string[] = [];
    for (const title of titles) {
      await uploadArtwork({ title });
      urls.push(page.url());
    }

    const pager = page.getByRole("navigation", { name: "前後の作品" });
    const heading = (title: string) =>
      page.getByRole("heading", { name: title, exact: true });

    // 2枚目: 新しい方 (3枚目) と古い方 (1枚目) の両方へのリンクがある
    await page.goto(urls[1]);
    await expect(heading(titles[1])).toBeVisible();
    await expect(pager.getByRole("link")).toHaveCount(2);

    await pager.getByRole("link", { name: titles[2] }).click();
    await expect(page).toHaveURL(urls[2]);
    await expect(heading(titles[2])).toBeVisible();
    // 3枚目は最新なので、古い方 (2枚目) へのリンクだけ
    await expect(pager.getByRole("link")).toHaveCount(1);

    await pager.getByRole("link", { name: titles[1] }).click();
    await expect(page).toHaveURL(urls[1]);
    await pager.getByRole("link", { name: titles[0] }).click();
    await expect(page).toHaveURL(urls[0]);
    await expect(heading(titles[0])).toBeVisible();
    // 1枚目は最古なので、新しい方 (2枚目) へのリンクだけ
    await expect(pager.getByRole("link")).toHaveCount(1);
    await expect(pager.getByRole("link", { name: titles[1] })).toBeVisible();
  });

  test("他のユーザーの作品は前後の作品に含まれない", async ({
    browser,
    page,
    uploadArtwork,
  }, testInfo) => {
    const title = `自分の作品 ${uniqueSuffix()}`;
    await uploadArtwork({ title });
    const artworkURL = page.url();

    // 別のユーザーが後から投稿しても、自分の作品の「新しい方」には出てこない
    const otherContext = await browser.newContext({
      baseURL: testInfo.project.use.baseURL,
      extraHTTPHeaders: { "X-Forwarded-User": `e2e-other-${uniqueSuffix()}` },
    });
    try {
      const otherPage = await otherContext.newPage();
      await uploadArtworkOn(otherPage, {
        title: `他人の作品 ${uniqueSuffix()}`,
      });
    } finally {
      await otherContext.close();
    }

    await page.goto(artworkURL);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
    await expect(
      page.getByRole("navigation", { name: "前後の作品" }).getByRole("link"),
    ).toHaveCount(0);
  });

  test("作品詳細ページのタグ・投稿者リンクから遷移し、ブラウザの戻る・進むで行き来できる", async ({
    page,
    kmcid,
    uploadArtwork,
  }) => {
    const suffix = uniqueSuffix();
    const title = `リンク遷移 ${suffix}`;
    const tag = `遷移タグ${suffix}`;
    await uploadArtwork({ title, tags: [tag] });
    const artworkURL = page.url();

    await page.getByRole("link", { name: `#${tag}` }).click();
    await expect(page).toHaveURL(`/tagged_artworks/${encodeURIComponent(tag)}`);
    await expect(
      page.getByRole("heading", { name: `タグ"${tag}"の絵たち` }),
    ).toBeVisible();

    await page.goBack();
    await expect(page).toHaveURL(artworkURL);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();

    await page.goForward();
    await expect(
      page.getByRole("heading", { name: `タグ"${tag}"の絵たち` }),
    ).toBeVisible();

    // タグ別一覧 → 作品詳細 → 投稿者のページ
    await page.getByRole("link", { name: title, exact: true }).click();
    await expect(page).toHaveURL(artworkURL);
    await page.getByRole("link", { name: kmcid, exact: true }).click();
    await expect(page).toHaveURL(`/users/${kmcid}`);
    await expect(
      page.getByRole("heading", { name: `${kmcid}の作品置場` }),
    ).toBeVisible();
  });

  test("記号を含むタグのリンクから、そのタグの作品一覧に遷移できる", async ({
    page,
    baseURL,
  }) => {
    const suffix = uniqueSuffix();
    const tags = [
      `100%${suffix}`,
      `%23${suffix}`,
      `a/b?c=d&e ${suffix}`,
      // エンコードしないと、別のサイトへのリンクとして解釈される
      `../\t/example.com/${suffix}`,
    ];
    const title = `記号のタグ ${suffix}`;
    const id = await seedArtwork(page.request, baseURL!, { title, tags });

    for (const from of [`/artwork/${id}`, "/tags"]) {
      for (const tag of tags) {
        await page.goto(from);
        const link = page.locator('a[href*="/tagged_artworks/"]').filter({
          hasText: `#${tag}`,
        });
        const expectedURL = new URL(
          `/tagged_artworks/${encodeURIComponent(tag)}`,
          baseURL,
        ).href;
        // 新しいタブで開いたときに使われる、ブラウザが解釈したリンク先
        expect(
          await link.evaluate((a) => (a as HTMLAnchorElement).href),
        ).toBe(expectedURL);

        await link.click();
        await expect(page).toHaveURL(expectedURL);
        const artwork = page.getByRole("link", { name: title, exact: true });
        await expect(artwork).toBeVisible();

        // URLを直接開いた場合
        await page.reload();
        await expect(artwork).toBeVisible();
      }
    }
  });

  test("トップページの「もっと見る」から最新の絵の一覧に遷移し、年齢制限で絞り込める", async ({
    page,
    uploadArtwork,
  }) => {
    const suffix = uniqueSuffix();
    const safeTitle = `全年齢の絵 ${suffix}`;
    const r18Title = `R-18の絵 ${suffix}`;
    await uploadArtwork({ title: safeTitle });
    await uploadArtwork({ title: r18Title, rating: "R-18" });

    await page.goto("/");
    await page.getByRole("link", { name: "もっと見る" }).click();
    await expect(page).toHaveURL("/artworks");
    await expect(page.getByRole("heading", { name: "最新の絵" })).toBeVisible();

    const ratingSelect = page.locator("#rating-select");
    const artworkLink = (title: string) =>
      page.getByRole("link", { name: title, exact: true });

    // 既定は全年齢のみ
    await expect(ratingSelect).toHaveValue("safe");
    await expect(artworkLink(safeTitle)).toBeVisible();
    await expect(artworkLink(r18Title)).toHaveCount(0);

    await ratingSelect.selectOption("r_18");
    await expect(page).toHaveURL("/artworks?mode=r_18");
    await expect(artworkLink(r18Title)).toBeVisible();
    await expect(artworkLink(safeTitle)).toHaveCount(0);

    await ratingSelect.selectOption("all");
    await expect(page).toHaveURL("/artworks?mode=all");
    await expect(artworkLink(r18Title)).toBeVisible();
    await expect(artworkLink(safeTitle)).toBeVisible();

    // 戻るとURLに合わせて絞り込みも戻る
    await page.goBack();
    await expect(ratingSelect).toHaveValue("r_18");
    await expect(artworkLink(safeTitle)).toHaveCount(0);
  });

  test("年齢制限のある作品の詳細ページから、同じ年齢制限の一覧に遷移できる", async ({
    page,
    uploadArtwork,
  }) => {
    const title = `R-18Gの絵 ${uniqueSuffix()}`;
    await uploadArtwork({ title, rating: "R-18G" });

    await page.getByRole("link", { name: "R-18G", exact: true }).click();
    await expect(page).toHaveURL("/artworks?mode=r_18g");
    await expect(page.locator("#rating-select")).toHaveValue("r_18g");
    await expect(
      page.getByRole("link", { name: title, exact: true }),
    ).toBeVisible();
  });

  for (const { tag, mode } of [
    { tag: "R-18", mode: "r_18" },
    { tag: "R-18G", mode: "r_18g" },
  ]) {
    test(`${tag} のタグページから、同じ年齢制限の一覧にリダイレクトされる`, async ({
      page,
    }) => {
      await page.goto(`/tagged_artworks/${tag}`);
      await expect(page).toHaveURL(`/artworks?mode=${mode}`);
      await expect(page.locator("#rating-select")).toHaveValue(mode);
    });
  }

  test("アップロード後に戻ると、アップロード画面ではなく元のページに戻る", async ({
    page,
    uploadArtwork,
  }) => {
    await page.goto("/tags");
    const title = `履歴 ${uniqueSuffix()}`;
    await uploadArtwork({ title });

    // アップロード完了時の遷移は履歴を置き換える (replace) ので、フォームには戻らない
    await page.goBack();
    await expect(page).toHaveURL("/tags");
  });

  test("旧URL (/illust/:folder_id) は作品詳細ページにリダイレクトされる", async ({
    page,
    uploadArtwork,
  }) => {
    const title = `旧URL ${uniqueSuffix()}`;
    await uploadArtwork({ title });
    const artworkURL = page.url();
    const folderId = folderIdFromArtworkURL(artworkURL);

    await page.goto(`/illust/${folderId}`);
    await expect(page).toHaveURL(artworkURL);
    await expect(page.getByRole("heading", { name: title })).toBeVisible();
  });

  test("存在しない作品の旧URLでは、見つからない旨が表示される", async ({
    page,
  }) => {
    await page.goto("/illust/999999999");
    await expect(page).toHaveURL("/illust/999999999");
    await expect(page.getByText("artwork not found")).toBeVisible();
  });

  test("存在しないページではNot Foundが表示される", async ({ page }) => {
    await page.goto("/no/such/page");
    await expect(page.getByText("ページがみつかりません")).toBeVisible();
    await expect(page.getByText("/no/such/page")).toBeVisible();

    // ヘッダーからは通常のページに戻れる
    await page.getByRole("link", { name: "タグ検索" }).click();
    await expect(
      page.getByRole("heading", { name: "タグまとめ" }),
    ).toBeVisible();
  });
});
