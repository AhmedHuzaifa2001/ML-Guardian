import re
import pandas as pd
import numpy as np
from sklearn.utils.multiclass import type_of_target


class DatasetProfiler:

    def __init__(self, df: pd.DataFrame):

        if not isinstance(df, pd.DataFrame):
            raise TypeError("Not a pandas DataFrame")

        if df.empty:
            raise ValueError("DataFrame is empty")

        if not df.columns.is_unique:
            raise ValueError("Duplicate column names detected")

        if not all(isinstance(col, str) for col in df.columns):
            raise ValueError("Column names must be strings")

        self.df = df

    @staticmethod
    def _safe_float(value, decimals: int = 4):

        """Convert numerical values into JSON-safe floats."""

        if value is None or pd.isna(value):
            return None

        if not np.isfinite(value):
            return None

        return round(float(value), decimals)

    @staticmethod
    def _clean_series(series: pd.Series) -> pd.Series:
        """Exclude missing and actual infinite values without changing rows in the source."""
        return series[~series.isin([np.inf, -np.inf])].dropna()

    def get_dataset_overview(self) -> dict:

        """Generate dataset-level statistics."""

        rows, columns = self.df.shape

        duplicate_rows = int(self.df.duplicated().sum())

        missing_values = int(self.df.isna().sum().sum())

        memory_usage_mb = (
            self.df.memory_usage(deep=True).sum() / (1024 ** 2)
        )

        return {
            "rows": int(rows),
            "columns": int(columns),
            "duplicate_rows": duplicate_rows,
            "missing_values": missing_values,
            "memory_usage_mb": self._safe_float(memory_usage_mb)
        }

    def get_column_profiles(self) -> dict:

        """Generate basic statistics for every column."""

        column_profiles = {}

        for col, series in self.df.items():

            missing_count = int(series.isna().sum())

            column_profiles[col] = {
                "dtype": str(series.dtype),
                "missing_count": missing_count,
                "missing_pct": round(
                    missing_count / len(self.df) * 100, 2
                ),
                "unique_count": int(series.nunique(dropna=True))
            }

        return column_profiles

    def get_numeric_profiles(self) -> dict:

        """Generate advanced statistics for numerical columns."""

        numeric_profiles = {}

        numeric_df = self.df.select_dtypes(
            include="number",
            exclude=["complex", "timedelta"]
        )

        for col, series in numeric_df.items():

            # Count infinite values separately
            infinite_count = int(
                series.isin([np.inf, -np.inf]).sum()
            )

            # Remove missing and infinite values
            # excluding invalid observations from statistical calculations,
            # not deleting records from the dataset.
            clean_series = self._clean_series(series)

            if clean_series.empty:

                numeric_profiles[col] = {
                    "status": "no_valid_values",
                    "valid_count": 0,
                    "infinite_count": infinite_count,
                    "mean": None,
                    "median": None,
                    "std": None,
                    "min": None,
                    "max": None,
                    "q1": None,
                    "q3": None,
                    "iqr": None,
                    "skewness": None,
                    "kurtosis": None,
                    "zero_pct": None,
                    "negative_pct": None
                }

                continue

            # Central tendency
            mean = clean_series.mean()
            median = clean_series.median()

            # Dispersion
            std = clean_series.std()
            minimum = clean_series.min()
            maximum = clean_series.max()

            # Quartiles
            q1 = clean_series.quantile(0.25)
            q3 = clean_series.quantile(0.75)

            iqr = q3 - q1

            # Distribution shape
            skewness = clean_series.skew()
            kurtosis = clean_series.kurt()

            # Zero and negative percentages
            zero_pct = (clean_series == 0).mean() * 100

            negative_pct = (clean_series < 0).mean() * 100

            numeric_profiles[col] = {
                "status": "success",
                "valid_count": int(len(clean_series)),
                "infinite_count": infinite_count,
                "mean": self._safe_float(mean),
                "median": self._safe_float(median),
                "std": self._safe_float(std),
                "min": self._safe_float(minimum),
                "max": self._safe_float(maximum),
                "q1": self._safe_float(q1),
                "q3": self._safe_float(q3),
                "iqr": self._safe_float(iqr),
                "skewness": self._safe_float(skewness),
                "kurtosis": self._safe_float(kurtosis),
                "zero_pct": self._safe_float(zero_pct),
                "negative_pct": self._safe_float(negative_pct)
            }

        return numeric_profiles



    def get_categorical_profiles(
        self,
        rare_threshold: float = 0.05
    ) -> dict:

        """Generate statistical profiles for categorical columns."""

        if not 0 <= rare_threshold <= 1:
            raise ValueError("rare_threshold must be between 0 and 1")

        categorical_profiles = {}

        # Select categorical columns dynamically
        categorical_df = self.df.select_dtypes(
            include=["object", "string", "category", "bool"]
        )

        for col, series in categorical_df.items():

            # Exclude missing values temporarily
            clean_series = self._clean_series(series)

            # Handle entirely missing columns
            if clean_series.empty:

                categorical_profiles[col] = {
                    "status": "no_valid_values",
                    "valid_count": 0,
                    "unique_count": 0,
                    "cardinality_ratio": None,
                    "dominant_category_pct": None,
                    "singleton_count": 0,
                    "rare_category_count": 0,
                    "rare_observation_pct": None,
                    "is_constant": False
                }

                continue

            # Number of valid observations
            valid_count = len(clean_series)

            # Number of unique categories
            unique_count = clean_series.nunique()

            # Cardinality ratio
            cardinality_ratio = unique_count / valid_count

            # Frequency of each category
            value_counts = clean_series.value_counts()

            # Exclude unused categories
            value_counts = value_counts[value_counts > 0]

            # Relative frequency of each category
            proportions = value_counts / valid_count

            # Percentage of the most frequent category
            dominant_category_pct = proportions.max() * 100

            # Categories appearing exactly once
            singleton_count = (value_counts == 1).sum()

            # Identify rare categories
            rare_categories = proportions[
                proportions < rare_threshold
            ]

            # Number of rare categories
            rare_category_count = len(rare_categories)

            # Percentage of observations belonging to rare categories
            rare_observation_pct = rare_categories.sum() * 100

            # Check whether the column is constant
            is_constant = unique_count == 1

            categorical_profiles[col] = {
                "status": "success",
                "valid_count": int(valid_count),
                "unique_count": int(unique_count),
                "cardinality_ratio": self._safe_float(
                    cardinality_ratio
                ),
                "dominant_category_pct": self._safe_float(
                    dominant_category_pct
                ),
                "singleton_count": int(singleton_count),
                "rare_category_count": int(rare_category_count),
                "rare_observation_pct": self._safe_float(
                    rare_observation_pct
                ),
                "is_constant": bool(is_constant)
            }

        return categorical_profiles


    def detect_outliers(self, multiplier: float = 1.5) -> dict:

        """Detect potential numerical outliers using the IQR method."""

        if not np.isfinite(multiplier) or multiplier <= 0:
            raise ValueError("Multiplier must be finite and greater than 0")

        outlier_profiles = {}

        # Select numerical columns
        numeric_df = self.df.select_dtypes(
            include="number",
            exclude=["complex", "timedelta"]
        )

        for col, series in numeric_df.items():

            # Temporarily exclude missing and infinite values
            clean_series = self._clean_series(series)

            valid_count = len(clean_series)

            # Initialize a consistent output structure
            profile = {
                "status": None,
                "valid_count": int(valid_count),
                "q1": None,
                "q3": None,
                "iqr": None,
                "lower_bound": None,
                "upper_bound": None,
                "lower_outlier_count": None,
                "upper_outlier_count": None,
                "outlier_count": None,
                "outlier_pct": None
            }

            # Handle insufficient observations
            if valid_count < 4:

                profile["status"] = "insufficient_data"
                outlier_profiles[col] = profile

                continue

            # Calculate quartiles and IQR
            q1 = clean_series.quantile(0.25)
            q3 = clean_series.quantile(0.75)

            iqr = q3 - q1

            profile.update({
                "q1": self._safe_float(q1),
                "q3": self._safe_float(q3),
                "iqr": self._safe_float(iqr)
            })

            # Handle zero IQR
            if iqr == 0:

                profile["status"] = "zero_iqr"
                outlier_profiles[col] = profile

                continue

            # Calculate outlier boundaries
            lower_bound = q1 - multiplier * iqr
            upper_bound = q3 + multiplier * iqr

            # Identify lower and upper outliers
            lower_mask = clean_series < lower_bound
            upper_mask = clean_series > upper_bound

            # Count outliers
            lower_outlier_count = int(lower_mask.sum())
            upper_outlier_count = int(upper_mask.sum())

            outlier_count = (
                lower_outlier_count + upper_outlier_count
            )

            # Calculate outlier percentage
            outlier_pct = outlier_count / valid_count * 100

            # Store final results
            profile.update({
                "status": "success",
                "lower_bound": self._safe_float(lower_bound),
                "upper_bound": self._safe_float(upper_bound),
                "lower_outlier_count": lower_outlier_count,
                "upper_outlier_count": upper_outlier_count,
                "outlier_count": outlier_count,
                "outlier_pct": self._safe_float(outlier_pct)
            })

            outlier_profiles[col] = profile

        return outlier_profiles



    def detect_semantic_types(
        self,
        identifier_threshold: float = 0.95,
        categorical_threshold: int = 20,
        text_length_threshold: int = 50,
        datetime_threshold: float = 0.90,
        sample_size: int = 1000
    ) -> dict:

        """Detect potential semantic types and identifier columns."""

        # Validate parameters
        if not 0 < identifier_threshold <= 1:
            raise ValueError(
                "identifier_threshold must be between 0 and 1"
            )

        if not 0 < datetime_threshold <= 1:
            raise ValueError(
                "datetime_threshold must be between 0 and 1"
            )

        if categorical_threshold < 2:
            raise ValueError(
                "categorical_threshold must be at least 2"
            )

        if text_length_threshold <= 0 or sample_size <= 0:
            raise ValueError(
                "text_length_threshold and sample_size must be positive"
            )

        semantic_profiles = {}

        # Common identifier column-name patterns
        identifier_pattern = (
            r"(^|_)(id|uuid|guid|identifier|"
            r"email|nic|ssn|passport)(_|$)"
        )

        for col, series in self.df.items():

            # Check the physical data type
            is_numeric = (
                pd.api.types.is_numeric_dtype(series)
                and not pd.api.types.is_bool_dtype(series)
                and not pd.api.types.is_complex_dtype(series)
                and not pd.api.types.is_timedelta64_dtype(series)
            )

            # Temporarily exclude invalid observations
            clean_series = self._clean_series(series)

            valid_count = len(clean_series)

            unique_count = clean_series.nunique()

            cardinality_ratio = (
                unique_count / valid_count
                if valid_count > 0
                else None
            )

            # Normalize column names
            # Example: customerID -> customer_ID
            normalized_name = re.sub(
                r"([a-z0-9])([A-Z])",
                r"\1_\2",
                str(col)
            ).lower()

            normalized_name = re.sub(
                r"[^a-z0-9]+", "_", normalized_name
            )

            # Check whether the column name suggests an ID
            identifier_name_match = bool(
                re.search(
                    identifier_pattern,
                    normalized_name
                )
            )

            # Initialize the profile
            profile = {
                "dtype": str(series.dtype),
                "semantic_type": "unknown",
                "valid_count": int(valid_count),
                "unique_count": int(unique_count),
                "cardinality_ratio": self._safe_float(
                    cardinality_ratio
                ),
                "potential_identifier": False,
                "sequential_values": False,
                "requires_review": False,
                "identifier_name_match": identifier_name_match,
                "average_text_length": None,
                "datetime_parse_ratio": None,
                "reason": None
            }

            # 1. Empty column
            if valid_count == 0:

                profile["semantic_type"] = "empty"
                profile["reason"] = "No valid observations"

            # 2. Constant column
            elif unique_count == 1:

                profile["semantic_type"] = "constant"
                profile["reason"] = "Only one unique valid value"

            # 3. Boolean column
            elif pd.api.types.is_bool_dtype(series):

                profile["semantic_type"] = "boolean"
                profile["reason"] = "Boolean physical data type"

            # 4. Native datetime column
            elif pd.api.types.is_datetime64_any_dtype(series):

                profile["semantic_type"] = "datetime"
                profile["reason"] = "Datetime physical data type"

            # 5. Potential identifier
            elif (
                identifier_name_match
                and cardinality_ratio >= identifier_threshold
            ):

                profile["semantic_type"] = "identifier"
                profile["potential_identifier"] = True
                profile["requires_review"] = True

                profile["reason"] = (
                    "Identifier-like column name "
                    "with high uniqueness"
                )

            # 7. Numerical columns
            elif is_numeric:

                # Check whether all valid values are integers,
                # even if pandas stores them as floats.
                integer_like = bool(
                    (clean_series % 1 == 0).all()
                )

                # Sequential values are evidence, not proof of an identifier.
                is_sequential = False
                if (integer_like and valid_count >= 10
                        and cardinality_ratio >= identifier_threshold):
                    differences = clean_series.sort_values().diff().dropna()
                    is_sequential = bool(not differences.empty and (differences == 1).all())

                profile["sequential_values"] = is_sequential

                if unique_count == 2:
                    profile["semantic_type"] = "binary"
                    profile["reason"] = "Exactly two unique numerical values"
                elif is_sequential:
                    profile["semantic_type"] = "numerical"
                    profile["potential_identifier"] = True
                    profile["requires_review"] = True
                    profile["reason"] = "Sequential integer values; possible identifier requiring review"

                elif (
                    integer_like
                    and unique_count <= categorical_threshold
                    and cardinality_ratio <= 0.10
                ):

                    profile["semantic_type"] = "numeric_categorical"

                    profile["reason"] = (
                        "Integer-like values with low cardinality"
                    )

                else:

                    profile["semantic_type"] = "numerical"

                    profile["reason"] = (
                        "Numerical values without strong "
                        "identifier or categorical signals"
                    )

            # 8. String and categorical columns
            elif (
                pd.api.types.is_object_dtype(series)
                or pd.api.types.is_string_dtype(series)
                or isinstance(series.dtype, pd.CategoricalDtype)
            ):

                # Use a reproducible sample to limit processing cost
                sample = clean_series.sample(
                    n=min(valid_count, sample_size),
                    random_state=42
                ).astype(str)

                # Calculate average text length
                average_text_length = sample.str.len().mean()

                profile["average_text_length"] = self._safe_float(
                    average_text_length
                )

                # Check for common date-like string patterns
                date_like_mask = sample.str.contains(
                    r"\d{1,4}[-/]\d{1,2}[-/]\d{1,4}",
                    regex=True,
                    na=False
                )

                datetime_parse_ratio = 0.0

                # Attempt datetime parsing only when enough
                # observations have date-like patterns.
                if date_like_mask.mean() >= datetime_threshold:

                    parsed_dates = pd.to_datetime(
                        sample[date_like_mask],
                        errors="coerce",
                        format="mixed",
                        utc=True
                    )

                    datetime_parse_ratio = (
                        parsed_dates.notna().sum() / len(sample)
                    )

                profile["datetime_parse_ratio"] = self._safe_float(
                    datetime_parse_ratio
                )

                # Datetime stored as text
                if datetime_parse_ratio >= datetime_threshold:

                    profile["semantic_type"] = "datetime"

                    profile["reason"] = (
                        "Most sampled values are parseable dates"
                    )

                # Potential free-text feature
                elif average_text_length >= text_length_threshold:

                    profile["semantic_type"] = "free_text"

                    profile["reason"] = (
                        "High average string length"
                    )

                elif unique_count == 2:
                    profile["semantic_type"] = "binary"
                    profile["reason"] = "Exactly two unique categorical values"

                # Potential identifier stored as text
                elif (
                    valid_count >= 10
                    and cardinality_ratio >= identifier_threshold
                ):

                    profile["semantic_type"] = "high_cardinality_categorical"

                    profile["potential_identifier"] = True
                    profile["requires_review"] = True

                    profile["reason"] = (
                        "Highly unique string values; "
                        "possible identifier"
                    )

                # Low-cardinality categorical feature
                elif unique_count <= categorical_threshold:

                    profile["semantic_type"] = "categorical"

                    profile["reason"] = (
                        "Limited number of distinct categories"
                    )

                else:

                    profile["semantic_type"] = "high_cardinality_categorical"

                    profile["reason"] = (
                        "Large number of distinct categories"
                    )

            else:

                profile["reason"] = (
                    "Unsupported or unrecognized semantic type"
                )

            semantic_profiles[col] = profile

        return semantic_profiles


    def get_target_profile(
        self,
        target_col: str,
        problem_type: str = "auto",
        categorical_threshold: int = 20,
        imbalance_threshold: float = 3.0,
        max_classes: int = 100,
        max_class_distribution: int = 50
    ) -> dict:

        """Generate target-specific statistics for supervised ML."""

        # -----------------------------------------
        # 1. Validate input parameters
        # -----------------------------------------

        if target_col not in self.df.columns:
            raise ValueError(
                f"Target column '{target_col}' not found"
            )

        allowed_problem_types = {
            "auto",
            "classification",
            "regression"
        }

        if problem_type not in allowed_problem_types:
            raise ValueError("Invalid problem_type")

        if categorical_threshold < 2:
            raise ValueError(
                "categorical_threshold must be at least 2"
            )

        if (
            not np.isfinite(imbalance_threshold)
            or imbalance_threshold <= 1
        ):
            raise ValueError(
                "imbalance_threshold must be finite and greater than 1"
            )

        if max_classes < 2 or max_class_distribution < 1:
            raise ValueError("Invalid class limits")

        # -----------------------------------------
        # 2. Extract the target column
        # -----------------------------------------

        series = self.df[target_col]

        total_count = len(series)

        missing_count = int(series.isna().sum())

        missing_pct = missing_count / total_count * 100

        is_numeric = (
            pd.api.types.is_numeric_dtype(series)
            and not pd.api.types.is_bool_dtype(series)
            and not pd.api.types.is_complex_dtype(series)
            and not pd.api.types.is_timedelta64_dtype(series)
        )

        # -----------------------------------------
        # 3. Handle missing and infinite values
        # -----------------------------------------

        infinite_count = int(series.isin([np.inf, -np.inf]).sum())
        clean_series = self._clean_series(series)

        valid_count = len(clean_series)

        unique_count = clean_series.nunique()

        # -----------------------------------------
        # 4. Initialize the target profile
        # -----------------------------------------

        profile = {
            "status": None,
            "target_column": target_col,
            "dtype": str(series.dtype),
            "total_count": int(total_count),
            "valid_count": int(valid_count),
            "missing_count": missing_count,
            "missing_pct": self._safe_float(missing_pct),
            "infinite_count": infinite_count,
            "unique_count": int(unique_count),
            "is_constant": bool(unique_count == 1),
            "problem_type": None,
            "problem_type_source": None,
            "requires_review": False,
            "reason": None,
            "classification_profile": None,
            "regression_profile": None
        }

        # -----------------------------------------
        # 5. Handle invalid target conditions
        # -----------------------------------------

        if valid_count == 0:

            profile["status"] = "no_valid_values"

            profile["reason"] = (
                "Target contains no valid observations"
            )

            return profile

        if unique_count == 1:

            profile["status"] = "constant_target"

            profile["reason"] = (
                "Target contains only one unique valid value"
            )

            return profile

        if (
            pd.api.types.is_complex_dtype(series)
            or pd.api.types.is_datetime64_any_dtype(series)
            or pd.api.types.is_timedelta64_dtype(series)
        ):

            profile["status"] = "unsupported_target"

            profile["reason"] = (
                "Target data type is not currently supported"
            )

            return profile

        # -----------------------------------------
        # 6. Infer the ML problem type
        # -----------------------------------------

        if problem_type == "auto":

            profile["problem_type_source"] = (
                "deterministic_heuristic"
            )

            profile["requires_review"] = True

            if not is_numeric:

                detected_problem = "classification"

                reason = "Non-numerical target"

            elif unique_count == 2:

                detected_problem = "classification"

                reason = "Target has two unique values"

            else:

                integer_like = bool(
                    (clean_series % 1 == 0).all()
                )

                cardinality_ratio = (
                    unique_count / valid_count
                )

                if (
                    integer_like
                    and unique_count <= categorical_threshold
                    and cardinality_ratio <= 0.10
                ):

                    detected_problem = "classification"

                    reason = (
                        "Integer-like target with low cardinality"
                    )

                else:

                    detected_problem = "regression"

                    reason = (
                        "Numerical target without strong "
                        "classification signals"
                    )

        else:

            detected_problem = problem_type

            profile["problem_type_source"] = "user_defined"

            reason = "Problem type explicitly specified"

        profile["reason"] = reason

        # -----------------------------------------
        # 7. Classification target profiling
        # -----------------------------------------

        if detected_problem == "classification":

            # Normalize extension dtypes for sklearn without changing labels.
            try:
                labels = clean_series.to_numpy(dtype=float) if is_numeric else clean_series.to_numpy()
                if pd.api.types.is_bool_dtype(series):
                    labels = clean_series.to_numpy(dtype=bool)
                target_type = type_of_target(labels)
            except (ValueError, TypeError):
                target_type = "unknown"

            if target_type not in {"binary", "multiclass"}:
                profile["status"] = "invalid_target_type"
                profile["reason"] = f"Target type '{target_type}' is not supported for classification"
                profile["requires_review"] = True
                return profile

            value_counts = clean_series.value_counts()

            # Exclude unused categorical levels
            value_counts = value_counts[value_counts > 0]

            class_count = len(value_counts)
            high_cardinality_target = class_count > max_classes
            if high_cardinality_target:
                profile["requires_review"] = True
                profile["reason"] = "Large number of target classes; verify classification objective"


            majority_count = int(value_counts.max())

            minority_count = int(value_counts.min())

            majority_class_pct = (
                majority_count / valid_count * 100
            )

            minority_class_pct = (
                minority_count / valid_count * 100
            )

            imbalance_ratio = (
                majority_count / minority_count
            )

            is_imbalanced = (
                imbalance_ratio >= imbalance_threshold
            )

            # Distinguish binary and multiclass classification
            if class_count == 2:

                profile["problem_type"] = (
                    "binary_classification"
                )

            else:

                profile["problem_type"] = (
                    "multiclass_classification"
                )

            # Store counts without exposing raw target labels
            class_distribution = []

            for index, count in enumerate(
                value_counts.head(max_class_distribution).tolist(), start=1
            ):

                class_distribution.append({
                    "class_id": f"class_{index}",
                    "count": int(count),
                    "percentage": self._safe_float(
                        count / valid_count * 100
                    )
                })

            profile["classification_profile"] = {
                "class_count": int(class_count),
                "class_distribution": class_distribution,
                "high_cardinality_target": high_cardinality_target,
                "distribution_truncated": class_count > max_class_distribution,
                "reported_class_count": len(class_distribution),
                "omitted_class_count": class_count - len(class_distribution),
                "omitted_observation_count": int(value_counts.iloc[max_class_distribution:].sum()),
                "majority_class_count": majority_count,
                "minority_class_count": minority_count,
                "majority_class_pct": self._safe_float(
                    majority_class_pct
                ),
                "minority_class_pct": self._safe_float(
                    minority_class_pct
                ),
                "imbalance_ratio": self._safe_float(
                    imbalance_ratio
                ),
                "is_imbalanced": bool(is_imbalanced),
                "imbalance_threshold": float(
                    imbalance_threshold
                )
            }

        # -----------------------------------------
        # 8. Regression target profiling
        # -----------------------------------------

        elif detected_problem == "regression":

            profile["problem_type"] = "regression"

            if not is_numeric:

                profile["status"] = "invalid_target_type"

                profile["reason"] = (
                    "Regression requires a supported numerical target"
                )

                return profile

            profile["regression_profile"] = {
                "mean": self._safe_float(
                    clean_series.mean()
                ),
                "median": self._safe_float(
                    clean_series.median()
                ),
                "std": self._safe_float(
                    clean_series.std()
                ),
                "min": self._safe_float(
                    clean_series.min()
                ),
                "max": self._safe_float(
                    clean_series.max()
                ),
                "skewness": self._safe_float(
                    clean_series.skew()
                ),
                "zero_pct": self._safe_float(
                    (clean_series == 0).mean() * 100
                ),
                "negative_pct": self._safe_float(
                    (clean_series < 0).mean() * 100
                )
            }

        profile["status"] = "success"

        return profile



    def get_correlations(
        self,
        target_col: str = None,
        method: str = "pearson",
        correlation_threshold: float = 0.85,
        leakage_threshold: float = 0.98,
        min_periods: int = 10,
        max_pairs: int = 50,
        max_numeric_columns: int = 200,
        problem_type: str = "auto"
    ) -> dict:

        """Analyze numerical feature and target correlations."""

        # -----------------------------------------
        # 1. Validate parameters
        # -----------------------------------------

        if method not in {"pearson", "spearman", "kendall"}:
            raise ValueError("Unsupported correlation method")

        if not 0 <= correlation_threshold <= 1:
            raise ValueError(
                "correlation_threshold must be between 0 and 1"
            )

        if not 0 <= leakage_threshold <= 1:
            raise ValueError(
                "leakage_threshold must be between 0 and 1"
            )

        if min_periods < 2:
            raise ValueError("min_periods must be at least 2")

        if max_pairs <= 0:
            raise ValueError("max_pairs must be positive")

        if max_numeric_columns < 2:
            raise ValueError(
                "max_numeric_columns must be at least 2"
            )

        if (
            target_col is not None
            and target_col not in self.df.columns
        ):
            raise ValueError(
                f"Target column '{target_col}' not found"
            )

        # -----------------------------------------
        # 2. Select numerical columns
        # -----------------------------------------

        numeric_df = self.df.select_dtypes(
            include="number",
            exclude=["complex", "timedelta"]
        )

        if target_col is not None and pd.api.types.is_bool_dtype(self.df[target_col]):
            numeric_df = numeric_df.copy()
            numeric_df[target_col] = self.df[target_col].astype("float64")

        # Replace infinite values temporarily
        numeric_df = numeric_df.replace(
            [np.inf, -np.inf], np.nan
        )

        # Nominal multiclass labels do not have a meaningful numeric order.
        target_is_multiclass = False
        if target_col is not None:
            target_info = self.get_target_profile(target_col, problem_type=problem_type)
            target_is_multiclass = target_info["problem_type"] == "multiclass_classification"
            if target_is_multiclass:
                numeric_df = numeric_df.drop(columns=[target_col], errors="ignore")

        original_numeric_count = numeric_df.shape[1]

        # -----------------------------------------
        # 3. Exclude unsuitable columns
        # -----------------------------------------

        excluded_columns = []

        for col, series in numeric_df.items():

            valid_count = int(series.notna().sum())
            unique_count = int(series.nunique())

            if valid_count < min_periods:

                excluded_columns.append({
                    "column": col,
                    "reason": "insufficient_data"
                })

            elif unique_count <= 1:

                excluded_columns.append({
                    "column": col,
                    "reason": "constant_column"
                })

        numeric_df = numeric_df.drop(
            columns=[
                item["column"]
                for item in excluded_columns
            ]
        )

        # -----------------------------------------
        # 4. Initialize result
        # -----------------------------------------

        profile = {
            "status": None,
            "method": method,
            "correlation_threshold": correlation_threshold,
            "leakage_threshold": leakage_threshold,
            "min_periods": min_periods,
            "numeric_column_count": int(
                original_numeric_count
            ),
            "analyzed_column_count": int(
                numeric_df.shape[1]
            ),
            "excluded_columns": excluded_columns,
            "high_correlation_pairs": [],
            "high_correlation_pair_count": 0,
            "target_column": target_col,
            "target_correlation_status": (
                "not_requested"
                if target_col is None
                else "not_analyzed"
            ),
            "target_correlations": [],
            "potential_leakage_features": [],
            "potential_leakage_count": 0,
            "reason": None
        }

        # -----------------------------------------
        # 5. Handle insufficient columns
        # -----------------------------------------

        if numeric_df.shape[1] < 2:

            profile["status"] = "insufficient_columns"

            profile["reason"] = (
                "At least two eligible numerical "
                "columns are required"
            )

            return profile

        # Prevent expensive correlation calculations
        # on extremely wide datasets.

        if numeric_df.shape[1] > max_numeric_columns:

            profile["status"] = "column_limit_exceeded"

            profile["reason"] = (
                "Numerical column count exceeds "
                "the configured correlation budget"
            )

            return profile

        # -----------------------------------------
        # 6. Calculate correlation matrix
        # -----------------------------------------

        correlation_matrix = numeric_df.corr(
            method=method,
            min_periods=min_periods
        )

        # Count overlapping valid observations.
        # This ensures each pair has enough
        # observations for analysis.

        valid_matrix = numeric_df.notna().astype("int64")

        pairwise_counts = (
            valid_matrix.T @ valid_matrix
        )

        # -----------------------------------------
        # 7. Analyze feature-feature correlations
        # -----------------------------------------

        high_correlation_pairs = []

        columns = correlation_matrix.columns

        for i in range(len(columns)):

            for j in range(i + 1, len(columns)):

                feature_1 = columns[i]
                feature_2 = columns[j]

                # Target correlations are handled separately
                if target_col in {feature_1, feature_2}:
                    continue

                correlation = correlation_matrix.iloc[i, j]

                valid_count = int(
                    pairwise_counts.loc[feature_1, feature_2]
                )

                # Skip unreliable or undefined correlations
                if (
                    valid_count < min_periods
                    or not np.isfinite(correlation)
                ):
                    continue

                if abs(correlation) >= correlation_threshold:

                    high_correlation_pairs.append({
                        "feature_1": feature_1,
                        "feature_2": feature_2,
                        "correlation": float(correlation),
                        "absolute_correlation": float(
                            abs(correlation)
                        ),
                        "valid_count": valid_count
                    })

        # Rank strongest correlations first
        high_correlation_pairs.sort(
            key=lambda item: item["absolute_correlation"],
            reverse=True
        )

        profile["high_correlation_pair_count"] = len(
            high_correlation_pairs
        )

        # Limit output size
        profile["high_correlation_pairs"] = (
            high_correlation_pairs[:max_pairs]
        )

        # -----------------------------------------
        # 8. Analyze feature-target correlations
        # -----------------------------------------

        if target_col is not None:

            if target_is_multiclass:
                profile["target_correlation_status"] = "multiclass_target_not_supported"
            elif target_col not in correlation_matrix.columns:

                profile["target_correlation_status"] = (
                    "target_not_eligible_for_numeric_correlation"
                )

            else:

                target_correlations = []
                potential_leakage_features = []

                for feature in columns:

                    if feature == target_col:
                        continue

                    correlation = correlation_matrix.loc[
                        feature, target_col
                    ]

                    valid_count = int(
                        pairwise_counts.loc[
                            feature, target_col
                        ]
                    )

                    if (
                        valid_count < min_periods
                        or not np.isfinite(correlation)
                    ):
                        continue

                    result = {
                        "feature": feature,
                        "correlation": float(correlation),
                        "absolute_correlation": float(
                            abs(correlation)
                        ),
                        "valid_count": valid_count
                    }

                    target_correlations.append(result)

                    # Flag potential leakage
                    # A high correlation is not proof of leakage.

                    if abs(correlation) >= leakage_threshold:

                        potential_leakage_features.append({
                            **result,
                            "reason": (
                                "Very high target correlation; "
                                "investigate feature availability "
                                "and target leakage"
                            ),
                            "requires_review": True
                        })

                target_correlations.sort(
                    key=lambda item: item["absolute_correlation"],
                    reverse=True
                )

                potential_leakage_features.sort(
                    key=lambda item: item["absolute_correlation"],
                    reverse=True
                )

                profile["target_correlations"] = (
                    target_correlations[:max_pairs]
                )

                profile["potential_leakage_count"] = len(
                    potential_leakage_features
                )

                profile["potential_leakage_features"] = (
                    potential_leakage_features[:max_pairs]
                )

                profile["target_correlation_status"] = (
                    "success"
                    if target_correlations
                    else "no_valid_pairs"
                )

        # Round values only after threshold checks and ranking
        for key in [
            "high_correlation_pairs",
            "target_correlations",
            "potential_leakage_features"
        ]:

            for item in profile[key]:

                item["correlation"] = self._safe_float(
                    item["correlation"]
                )

                item["absolute_correlation"] = self._safe_float(
                    item["absolute_correlation"]
                )

        profile["status"] = "success"

        return profile


    def generate_profile(
    self,
    target_col: str = None,
    problem_type: str = "auto"
) -> dict:

        profile = {
            "overview": self.get_dataset_overview(),
            "column_profiles": self.get_column_profiles(),
            "numeric_profiles": self.get_numeric_profiles(),
            "categorical_profiles": self.get_categorical_profiles(),
            "outlier_profiles": self.detect_outliers(),
            "semantic_profiles": self.detect_semantic_types(),

            "correlation_profiles": self.get_correlations(
                target_col=target_col, problem_type=problem_type
            ),

            "target_profile": None
        }

        if target_col is not None:

            profile["target_profile"] = self.get_target_profile(
                target_col=target_col,
                problem_type=problem_type
            )

        return profile
