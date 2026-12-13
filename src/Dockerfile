# AWS公式のLambda用Python 3.12ベースイメージを土台にする
FROM public.ecr.aws/lambda/python:3.12

# requirements.txtに記載されたライブラリを
# Lambdaの実行フォルダ(${LAMBDA_TASK_ROOT})へコピーする
COPY requirements.txt ${LAMBDA_TASK_ROOT}

# キャッシュを残さず軽量に保ちながらライブラリを一括インストールする
RUN pip install --no-cache-dir -r requirements.txt

# ETL処理本体のhandler.pyを同じ実行フォルダへコピーする
COPY config.py storage.py handler.py ${LAMBDA_TASK_ROOT}/

# Lambda起動時に handler.py の lambda_handler 関数を呼び出す指定
CMD [ "handler.lambda_handler" ]
