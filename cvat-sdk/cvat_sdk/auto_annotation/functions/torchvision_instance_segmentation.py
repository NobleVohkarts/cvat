# Copyright (C) CVAT.ai Corporation
#
# SPDX-License-Identifier: MIT

import math
from collections.abc import Iterator

import numpy as np
import PIL.Image
from skimage import measure
from torch import Tensor

import cvat_sdk.auto_annotation as cvataa
import cvat_sdk.models as models
from cvat_sdk.masks import encode_mask

from ._torchvision import TorchvisionFunction


def _signed_area(contour: np.ndarray) -> float:
    ys, xs = contour.T

    # With Y pointing downwards, outer contours have a positive shoelace sum.
    return (np.sum(xs * np.roll(ys, -1)) - np.sum(ys * np.roll(xs, -1))) / 2


def _generate_shapes(
    context: cvataa.DetectionFunctionContext, box: Tensor, mask: Tensor, label: Tensor
) -> Iterator[models.LabeledShapeRequest]:
    LEVEL = 0.5
    MIN_AREA_RATIO = 0.75

    if context.conv_mask_to_poly:
        mask_array = mask[0].detach().numpy()
        height, width = mask_array.shape
        # A polygon confined to a single row or column has zero area.
        if height < 2 or width < 2:
            return

        # find_contours can leave contours open at image edges. Add a background
        # border only when foreground reaches an edge to avoid copying every mask.
        edges = (mask_array[0], mask_array[-1], mask_array[:, 0], mask_array[:, -1])
        touches_border = any(np.any(edge >= LEVEL) for edge in edges)
        if touches_border:
            mask_array = np.pad(mask_array, 1)

        # Since we treat mask values of exactly LEVEL as true, we'd like them
        # to also be considered high by find_contours. And for that, the level
        # parameter must be slightly less than LEVEL.
        contours = measure.find_contours(mask_array, level=math.nextafter(LEVEL, 0))

        for contour in contours:
            if touches_border:
                contour = np.clip(contour - 1, 0, (height - 1, width - 1))

            area = _signed_area(contour)
            if area <= 0:
                continue

            # A thin rectangle can simplify to a triangle with only half its area.
            # Retry at subpixel precision to avoid keeping every point on long edges.
            for tolerance in (2.5, 0.25):
                approx_contour = measure.approximate_polygon(contour, tolerance=tolerance)
                if _signed_area(approx_contour) >= MIN_AREA_RATIO * area:
                    break
            else:
                approx_contour = contour

            yield cvataa.polygon(label.item(), approx_contour[:, ::-1].ravel().tolist())

    else:
        yield cvataa.mask(label.item(), encode_mask(mask[0] >= LEVEL, box.tolist()))


class _TorchvisionInstanceSegmentationFunction(TorchvisionFunction):
    _label_type = "mask"

    def detect(
        self, context: cvataa.DetectionFunctionContext, image: PIL.Image.Image
    ) -> list[models.LabeledShapeRequest]:
        conf_threshold = context.conf_threshold or 0
        results = self._model([self._transforms(image)])

        return [
            shape
            for result in results
            for box, mask, label, score in zip(
                result["boxes"], result["masks"], result["labels"], result["scores"]
            )
            if score >= conf_threshold
            for shape in _generate_shapes(context, box, mask, label)
        ]


create = _TorchvisionInstanceSegmentationFunction
