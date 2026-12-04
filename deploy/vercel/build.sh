#!/bin/bash
# Assembles ./crosspilot-demo from the repo for Vercel.
# Deploy: bash build.sh && cd crosspilot-demo && npx vercel deploy --prod
set -e; cd "$(dirname "$0")"; R=../..; O=crosspilot-demo
rm -rf $O/public $O/api; mkdir -p $O/public $O/api/_lib/app/data $O/api/_lib/data
cp -R $R/app/. $O/public/; find $O -name .DS_Store -delete
cp shim.js $O/public/shim.js
sed -i '' 's#<script src="ui.js"></script>#<script src="shim.js"></script><script src="ui.js"></script>#' $O/public/index.html $O/public/customer.html
grep -q shim.js $O/public/index.html; grep -q shim.js $O/public/customer.html
cp clients.py $O/api/; cp $R/server.py $O/api/_lib/; mkdir $O/api/_lib/src; cp $R/src/*.py $O/api/_lib/src/
cp $R/app/data/clients.json $O/api/_lib/app/data/; cp $R/data/model.json $R/data/products_pt.json $O/api/_lib/data/
echo '{"framework":null,"buildCommand":null,"installCommand":null,"outputDirectory":"public","functions":{"api/clients.py":{"includeFiles":"api/_lib/**"}},"headers":[{"source":"/(.*)","headers":[{"key":"X-Robots-Tag","value":"noindex"},{"key":"Cache-Control","value":"no-cache"}]}]}' > $O/vercel.json
