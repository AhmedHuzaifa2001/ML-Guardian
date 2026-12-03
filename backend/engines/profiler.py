
import pandas as pd
import numpy as np


class DatasetProfiler:

    def __init__(self, df: pd.DataFrame):

        if not isinstance(df , pd.DataFrame):
            raise TypeError("Not a pandas DataFrame")

        # TODO 2:
        # Check whether the DataFrame is empty.
        # If empty, raise ValueError.
        if df.empty:
            raise ValueError("DataFrame is Empty")
        self.df = df

    def get_dataset_overview(self) -> dict:

        # TODO 3:
        # Get the number of rows and columns.
        rows = int(self.df.shape[0])
        columns = int(self.df.shape[1])

        # TODO 4:
        # Calculate the number of duplicate rows.
        duplicate_rows = int(self.df.duplicated().sum())
        # TODO 5:
        # Calculate the total number of missing values
        # across the entire dataset.
        missing_values = int(self.df.isna().sum().sum())

        # TODO 6:
        # Calculate total DataFrame memory usage
        # in MB, including object column contents.
        memory_usage_mb = float(self.df.memory_usage(deep=True).sum() / (1024 ** 2))

        return {
            "rows": rows,
            "columns": columns,
            "duplicate_rows": duplicate_rows,
            "missing_values": missing_values,
            "memory_usage_mb": round(memory_usage_mb, 4)
        }

    def get_column_profiles(self) -> dict:

        column_profiles = {}

        for col in self.df.columns:
            missing_count = int(self.df[col].isna().sum())

            column_profiles[col] = {
            "dtype": str(self.df[col].dtype),
            "missing_values": missing_count,
            "missing_percentage": float(missing_count / len(self.df)) * 100,
            "unique_non_null_values": int(self.df[col].nunique(dropna=True))
        }


        return column_profiles

    def generate_profile(self) -> dict:

        # TODO 9:
        # Call both methods and combine their results
        # into a single dictionary.

        overview = self.get_dataset_overview()
        column_profiles = self.get_column_profiles()
        return {
            "overview": overview,
            "column_profiles": column_profiles
        }
