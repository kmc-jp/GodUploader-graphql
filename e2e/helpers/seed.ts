// テストデータの投入ヘルパー
// 画面操作で大量の作品を投稿すると時間がかかるので、GraphQL API を直接呼び出して作品を作る

import { readFileSync } from "node:fs";
import type { APIRequestContext } from "@playwright/test";

import { fixtureImage } from "./fixtures";

const UPLOAD_ARTWORK_MUTATION = `
  mutation SeedArtwork($input: UploadArtworkInput!) {
    uploadArtwork(input: $input) {
      artwork {
        id
      }
    }
  }
`;

export type SeedArtworkInput = {
  title: string;
  caption?: string;
  tags?: string[];
  rating?: "safe" | "r_18" | "r_18g";
};

/**
 * 作品を1件投稿し、作品のIDを返す。
 * request は page.request など、テストのユーザー (X-Forwarded-User) と baseURL が設定されたものを渡す。
 */
export async function seedArtwork(
  request: APIRequestContext,
  baseURL: string,
  input: SeedArtworkInput,
): Promise<string> {
  const operations = {
    query: UPLOAD_ARTWORK_MUTATION,
    variables: {
      input: {
        title: input.title,
        caption: input.caption ?? "",
        tags: input.tags ?? [],
        rating: input.rating ?? "safe",
        files: [null],
      },
    },
  };

  const resp = await request.post("/api/graphql", {
    // mutation は Referer がフロントのURLで始まっていないと拒否される
    headers: { Referer: new URL("/", baseURL).toString() },
    multipart: {
      operations: JSON.stringify(operations),
      map: JSON.stringify({ "0": ["variables.input.files.0"] }),
      "0": {
        name: "seed.png",
        mimeType: "image/png",
        buffer: readFileSync(fixtureImage("small.png")),
      },
    },
  });
  if (!resp.ok()) {
    throw new Error(
      `failed to seed artwork: ${resp.status()} ${await resp.text()}`,
    );
  }
  const body = await resp.json();
  if (body.errors) {
    throw new Error(`failed to seed artwork: ${JSON.stringify(body.errors)}`);
  }
  return body.data.uploadArtwork.artwork.id;
}

/** 作品を古い順に count 件投稿する。タイトルは `${titlePrefix} 1` 〜 `${titlePrefix} ${count}` になる */
export async function seedArtworks(
  request: APIRequestContext,
  baseURL: string,
  count: number,
  titlePrefix: string,
  input: Omit<SeedArtworkInput, "title"> = {},
): Promise<void> {
  // 作成日時の順序を保証するため、直列に投稿する
  for (let i = 1; i <= count; i++) {
    await seedArtwork(request, baseURL, {
      ...input,
      title: `${titlePrefix} ${i}`,
    });
  }
}
