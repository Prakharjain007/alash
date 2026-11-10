"""Detector improvement pipeline (benchmark session, steps 3-5). Prints counts and scores only.

  step 3  make_label_set.py  -> wedding test set: pre-annotated Label Studio tasks you correct yourself
          eval_detector.py   -> real detector accuracy on your corrected labels (AP, recall at 95% precision)
  step 5  pseudo_label.py    -> confident automatic labels from thousands of unlabelled wedding photos
  step 4  prepare_training.py -> WIDER-format training set (Open Images faces + your labels + pseudo labels)
                                 for fine-tuning YuNet with libfacedetection.train (MIT), then ONNX export
Steps 1, 2 and 6 (mirror + fusion, native-resolution tiles, quality gate) are in the runtime FaceFinder:
backend/app/features/faces/providers.py and ml/src/facepipe/detector.py.
"""
