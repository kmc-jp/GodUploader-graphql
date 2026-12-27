import { ArtworkRatingEnum } from "../mutation/__generated__/UpdateArtworkMutation.graphql";

type AgeRestriction =
  | "UNSELECTED" // 選択していない (この設定では作品を投稿できない)
  | "SAFE" // 全年齢
  | "R-18"
  | "R-18G";

/** 作品の投稿・編集フォームに共通する入力値。components/ArtworkInfoForm の各入力欄が参照する */
export type ArtworkInformationValues = {
  title: string;
  caption: string;
  tags: string[];
  ageRestriction: AgeRestriction;
};

export const ageRestrictionToRating = (
  r: AgeRestriction,
): ArtworkRatingEnum | null => {
  switch (r) {
    case "SAFE":
      return "safe";
    case "R-18":
      return "r_18";
    case "R-18G":
      return "r_18g";
    default:
      return null;
  }
};

export const ratingToAgeRestriction = (
  r: ArtworkRatingEnum,
): AgeRestriction => {
  switch (r) {
    case "safe":
      return "SAFE";
    case "r_18":
      return "R-18";
    case "r_18g":
      return "R-18G";
    default:
      return "UNSELECTED";
  }
};
