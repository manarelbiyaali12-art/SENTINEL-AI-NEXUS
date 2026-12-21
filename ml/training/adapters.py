import numpy as np
from sklearn.base import ClassifierMixin, BaseEstimator

class CatBoostAdapter(ClassifierMixin, BaseEstimator):
    """Expose sklearn classifier tags to current VotingClassifier."""
    def __init__(self, iterations=150):
        self.iterations=iterations
    def fit(self,X,y):
        from catboost import CatBoostClassifier
        self.model_=CatBoostClassifier(iterations=self.iterations,depth=4,learning_rate=.05,l2_leaf_reg=5,random_seed=42,thread_count=2,verbose=False,allow_writing_files=False).fit(X,y)
        self.classes_=np.asarray(self.model_.classes_);self.n_features_in_=X.shape[1];return self
    def predict_proba(self,X):return self.model_.predict_proba(X)
    def predict(self,X):return np.asarray(self.model_.predict(X)).reshape(-1)

