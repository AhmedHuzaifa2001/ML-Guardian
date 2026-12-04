
import pandas as pd
import numpy as np


class DatasetProfiler:

    def __init__(self, df: pd.DataFrame):

        if not isinstance(df, pd.DataFrame):
            raise TypeError("Not a pandas DataFrame")

        if df.empty:
            raise ValueError("DataFrame is empty")

        if not df.columns.is_unique:
            raise ValueError("Duplicate column names detected")

        self.df = df

    @staticmethod
    def _safe_float(value, decimals: int = 4):

        """Convert numerical values into JSON-safe floats."""

        if value is None or pd.isna(value):
            return None

        if not np.isfinite(value):
            return None

        return round(float(value), decimals)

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
            clean_series = series.replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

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
            clean_series = series.dropna()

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
            clean_series = series.replace(
                [np.inf, -np.inf], np.nan
            ).dropna()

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



    def generate_profile(self) -> dict:

        """Combine all profiling results."""

        return {
        "overview": self.get_dataset_overview(),
        "column_profiles": self.get_column_profiles(),
        "numeric_profiles": self.get_numeric_profiles(),
        "categorical_profiles": self.get_categorical_profiles(),
        "outlier_profiles": self.detect_outliers() 

        }
