// craco.config.js
const path = require("path");
const webpack = require("webpack");
require("dotenv").config();

/**
 * The version the app reports, baked in at build time.
 *
 * `frontend/package.json` is the one place the number lives — bump it there
 * and the next build carries it. Nothing to ask at runtime: the version is a
 * fact about the bundle, not about the session.
 */
function appVersion() {
  return require("./package.json").version;
}

// Check if we're in development/preview mode (not production build)
// Craco sets NODE_ENV=development for start, NODE_ENV=production for build
const isDevServer = process.env.NODE_ENV !== "production";

// Environment variable overrides
const config = {
  enableHealthCheck: process.env.ENABLE_HEALTH_CHECK === "true",
};

// Conditionally load health check modules only if enabled
let WebpackHealthPlugin;
let setupHealthEndpoints;
let healthPluginInstance;

if (config.enableHealthCheck) {
  WebpackHealthPlugin = require("./plugins/health-check/webpack-health-plugin");
  setupHealthEndpoints = require("./plugins/health-check/health-endpoints");
  healthPluginInstance = new WebpackHealthPlugin();
}

let webpackConfig = {
  eslint: {
    configure: {
      extends: ["plugin:react-hooks/recommended"],
      plugins: ["react"],
      // ES2020 globals (BigInt, used by the IBAN check) for no-undef below.
      env: { es2020: true },
      rules: {
        "react-hooks/rules-of-hooks": "error",
        "react-hooks/exhaustive-deps": "warn",
        // An undefined component or `t` builds fine and only fails when the
        // screen renders. That shipped four crashes (the empty "Kunden"
        // list, attachment thumbnails, two admin tabs); fail the build instead.
        "no-undef": "error",
        "react/jsx-no-undef": "error",
      },
    },
  },
  // `craco test`: the ?only= query is a webpack feature (see above); the
  // test runner gets the whole file.
  jest: {
    configure: {
      moduleNameMapper: { '^(.*translations/index\\.js)\\?only=.*$': '$1' },
    },
  },
  webpack: {
    alias: {
      '@': path.resolve(__dirname, 'src'),
    },
    configure: (webpackConfig) => {

      // Add ignored patterns to reduce watched directories
        webpackConfig.watchOptions = {
          ...webpackConfig.watchOptions,
          ignored: [
            '**/node_modules/**',
            '**/.git/**',
            '**/build/**',
            '**/dist/**',
            '**/coverage/**',
            '**/public/**',
        ],
      };

      // Add health check plugin to webpack if enabled
      if (config.enableHealthCheck && healthPluginInstance) {
        webpackConfig.plugins.push(healthPluginInstance);
      }

      webpackConfig.plugins.push(new webpack.DefinePlugin({
        'process.env.REACT_APP_VERSION': JSON.stringify(appVersion()),
      }));

      // Turkish and Spanish out of the main bundle: LangContext imports
      // translations/index.js?only=de,en and loads ?only=tr / ?only=es on
      // demand. See plugins/lang-split/loader.js.
      webpackConfig.module.rules.unshift({
        test: /[\\/]src[\\/]translations[\\/]index\.js$/,
        resourceQuery: /only=/,
        enforce: 'pre',
        use: [{ loader: path.resolve(__dirname, 'plugins/lang-split/loader.js') }],
      });

      // CRA inlines the webpack runtime into index.html. Its content, and so
      // its hash, changes with every build, which a static Content-Security-
      // Policy in vercel.json cannot allow without 'unsafe-inline'. As a
      // separate file it is covered by script-src 'self'.
      webpackConfig.plugins = webpackConfig.plugins.filter(
        (p) => p.constructor.name !== 'InlineChunkHtmlPlugin');
      return webpackConfig;
    },
  },
};

webpackConfig.devServer = (devServerConfig) => {
  // Add health check endpoints if enabled
  if (config.enableHealthCheck && setupHealthEndpoints && healthPluginInstance) {
    const originalSetupMiddlewares = devServerConfig.setupMiddlewares;

    devServerConfig.setupMiddlewares = (middlewares, devServer) => {
      // Call original setup if exists
      if (originalSetupMiddlewares) {
        middlewares = originalSetupMiddlewares(middlewares, devServer);
      }

      // Setup health endpoints
      setupHealthEndpoints(devServer, healthPluginInstance);

      return middlewares;
    };
  }

  return devServerConfig;
};

// Wrap with visual edits (automatically adds babel plugin, dev server, and overlay in dev mode)
if (isDevServer) {
  try {
    const { withVisualEdits } = require("@emergentbase/visual-edits/craco");
    webpackConfig = withVisualEdits(webpackConfig);
  } catch (err) {
    if (err.code === 'MODULE_NOT_FOUND' && err.message.includes('@emergentbase/visual-edits/craco')) {
      console.warn(
        "[visual-edits] @emergentbase/visual-edits not installed — visual editing disabled."
      );
    } else {
      throw err;
    }
  }
}

module.exports = webpackConfig;
