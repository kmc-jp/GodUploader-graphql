import {
  closestCenter,
  DndContext,
  DragEndEvent,
  KeyboardSensor,
  PointerSensor,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  horizontalListSortingStrategy,
  SortableContext,
  sortableKeyboardCoordinates,
  useSortable,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import React, { useCallback, useMemo } from "react";
import { Alert, Button, Card, Spinner } from "react-bootstrap";
import { FormProvider, useFieldArray } from "react-hook-form";
import { graphql } from "react-relay";
import { useLazyLoadQuery } from "react-relay";

import { AgeRestrictionInput } from "../components/ArtworkInfoForm/AgeRestrictionInput";
import { CaptionInput } from "../components/ArtworkInfoForm/CaptionInput";
import { FilesizeBar } from "../components/ArtworkInfoForm/FilesizeBar";
import { ShareInput } from "../components/ArtworkInfoForm/ShareInput";
import { TagsInput } from "../components/ArtworkInfoForm/TagsInput";
import { TitleInput } from "../components/ArtworkInfoForm/TitleInput";
import { FormErrors } from "../components/FormErrors";
import { MAX_FILESIZE, MAX_FILESIZE_MB, sumFilesize } from "../forms/filesize";
import { useUploadArtworkForm } from "../forms/uploadArtwork";
import { UploadArtworkQuery } from "./__generated__/UploadArtworkQuery.graphql";

export const UploadArtwork: React.FC = () => {
  const { viewer } = useLazyLoadQuery<UploadArtworkQuery>(
    graphql`
      query UploadArtworkQuery {
        viewer {
          kmcid
        }
      }
    `,
    {},
    { fetchPolicy: "store-or-network" },
  );

  const { form, onSubmit } = useUploadArtworkForm({
    twitterUserName: viewer?.kmcid ?? "",
  });
  const {
    control,
    formState: { errors, isSubmitting },
  } = form;
  const { fields, append, remove, move } = useFieldArray({
    control,
    name: "files",
  });
  const totalFilesize = sumFilesize(fields.map(({ file }) => file));
  const filesizeLimitExceeded = totalFilesize >= MAX_FILESIZE;

  const handleFileChange: React.ChangeEventHandler<HTMLInputElement> = (e) => {
    append(Array.from(e.target.files ?? [], (file) => ({ file })));
  };

  const images = useMemo(
    () =>
      fields.map(({ id, file }) => ({ id, url: URL.createObjectURL(file) })),
    [fields],
  );

  const sensors = useSensors(
    useSensor(PointerSensor, {
      // 制約がないと押した時点でドラッグが始まり、画像の削除ボタンのクリックが無効になる
      activationConstraint: { distance: 5 },
    }),
    useSensor(KeyboardSensor, {
      coordinateGetter: sortableKeyboardCoordinates,
    }),
  );

  const handleDragEnd = useCallback(
    (event: DragEndEvent) => {
      const { active, over } = event;
      if (!over) {
        return;
      }
      if (active.id === over?.id) {
        return;
      }
      move(
        images.findIndex(({ id }) => id === active.id),
        images.findIndex(({ id }) => id === over.id),
      );
    },
    [images, move],
  );

  return (
    <Card>
      <Card.Header>画像のアップロード</Card.Header>
      <div className="panel-body px-4 py-4">
        <FormProvider {...form}>
          <form onSubmit={onSubmit}>
            <div className="mb-3">
              <p>
                アップロードする画像を追加{" "}
                <span className="text-danger">
                  (GIF/JPEG/PNG形式, 合計{MAX_FILESIZE_MB}MBまで,
                  先頭の画像がサムネイルになります)
                </span>
              </p>
              <input
                type="file"
                className="form-control"
                id="file"
                multiple
                accept="image/gif,image/png,image/jpeg"
                style={{ display: "none" }}
                onChange={handleFileChange}
              />
              <FilesizeBar
                filesize={totalFilesize}
                maxFilesize={MAX_FILESIZE}
              />
              {filesizeLimitExceeded && (
                <Alert variant="danger" className="mt-3">
                  アップロードするファイルのサイズが大きすぎます
                </Alert>
              )}
              <div className="d-flex mt-2">
                {images.length > 0 && (
                  <DndContext
                    sensors={sensors}
                    collisionDetection={closestCenter}
                    onDragEnd={handleDragEnd}
                  >
                    <SortableContext
                      items={images}
                      strategy={horizontalListSortingStrategy}
                    >
                      {images.map(({ id, url }, i) => (
                        <SortableImage
                          key={id}
                          id={id}
                          dataURL={url}
                          index={i}
                          handleDeleteImage={remove}
                        />
                      ))}
                    </SortableContext>
                  </DndContext>
                )}
                <label
                  htmlFor="file"
                  title="ここをタップして画像を追加"
                  className="form-label card"
                  style={{
                    width: 186,
                    height: 186,
                    cursor: "pointer",
                  }}
                >
                  <i
                    className="bi bi-plus-lg mx-auto my-auto"
                    style={{ fontSize: "2em" }}
                  ></i>
                </label>
              </div>
            </div>
            <div className="mb-3">
              <TitleInput />
            </div>
            <div className="mb-3">
              <CaptionInput />
            </div>
            <div className="mb-3">
              <TagsInput />
            </div>
            <div className="mb-3">
              <AgeRestrictionInput />
            </div>
            <ShareInput />
            <div>
              <Button
                type="submit"
                variant="primary"
                className="w-100"
                disabled={
                  fields.length === 0 || isSubmitting || filesizeLimitExceeded
                }
              >
                {isSubmitting ? (
                  <div className="d-flex align-items-center justify-content-center">
                    <Spinner size="sm" className="me-2" />
                    アップロード中……
                  </div>
                ) : (
                  "アップロードする"
                )}
              </Button>
            </div>
            <FormErrors errors={errors} className="mt-3" />
          </form>
        </FormProvider>
      </div>
    </Card>
  );
};

const SortableImage: React.FC<{
  id: string;
  index: number;
  dataURL: string;
  handleDeleteImage: (i: number) => void;
}> = ({ id, index, dataURL, handleDeleteImage }) => {
  const { attributes, listeners, setNodeRef, transform, transition } =
    useSortable({ id });

  return (
    <div
      className="card me-2"
      style={{
        width: 186,
        height: 186,
        backgroundImage: `url(${dataURL})`,
        backgroundSize: "contain",
        backgroundRepeat: "no-repeat",
        transform: CSS.Transform.toString(transform),
        transition: transition ?? undefined,
      }}
      ref={setNodeRef}
      {...attributes}
      {...listeners}
    >
      <button
        type="button"
        className="btn-close ms-auto"
        aria-label="この画像を削除する"
        onClick={() => handleDeleteImage(index)}
      ></button>
    </div>
  );
};
