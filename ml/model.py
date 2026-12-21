"""Portable inference for the trained, versioned JSON Ridge model."""

import math

from ml.contracts import (
    CANDIDATES, FEATURES, FEATURE_SCHEMA, SCHEMA, canonical, digest_bytes, is_digest,
    is_number, require, require_keys, validate_features,
)

DIMENSIONS = len(FEATURES) + len(CANDIDATES) * (len(FEATURES) + 1)
PARAMETERS = ("intercept", "coefficients", "means", "scales")
MINIMUM_GAIN = 0.05


def choose_pipeline(values):
    fastest = min(CANDIDATES, key=values.__getitem__)
    baseline = values["O2"]
    gain = (baseline - values[fastest]) / baseline
    return fastest if gain >= MINIMUM_GAIN else "O2"


def vector(features, candidate):
    active = [math.log1p(features[key]) for key in FEATURES]
    combined = active.copy()
    for identifier in CANDIDATES:
        if identifier == candidate:
            combined.extend((1.0, *active))
        else:
            combined.extend([0.0] * (len(active) + 1))
    return combined


def validate_model(model):
    require_keys(model, ("schema_version", "feature_schema_version", "candidates", "features",
                         "training", "parameters", "model_version"), "model")
    require(model["schema_version"] == SCHEMA and type(model["schema_version"]) is int
            and model["feature_schema_version"] == FEATURE_SCHEMA
            and type(model["feature_schema_version"]) is int
            and model["candidates"] == CANDIDATES and model["features"] == list(FEATURES),
            "incompatible model schema, features or candidates")
    version = model["model_version"]
    require(is_digest(version) and version == digest_bytes(canonical(
        {key: value for key, value in model.items() if key != "model_version"}
    )), "model digest mismatch")
    parameters = model["parameters"]
    require_keys(parameters, PARAMETERS, "model parameter")
    require(is_number(parameters["intercept"]), "invalid intercept")
    for name in ("coefficients", "means", "scales"):
        values = parameters[name]
        require(isinstance(values, list) and len(values) == DIMENSIONS
                and all(is_number(value) for value in values), f"invalid model {name}")
    require(all(value > 0 for value in parameters["scales"]), "invalid standardization scale")
    return model


def predictions(model, features):
    validate_features(features)
    parameters = model["parameters"]
    output = {}
    for candidate in CANDIDATES:
        adjusted = (
            weight * (value - mean) / scale
            for weight, value, mean, scale in zip(parameters["coefficients"],
                                                 vector(features, candidate),
                                                 parameters["means"], parameters["scales"])
        )
        predicted = math.exp(parameters["intercept"] + math.fsum(adjusted))
        require(math.isfinite(predicted) and predicted > 0, "invalid predicted runtime")
        output[candidate] = predicted
    return output
