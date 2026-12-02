if(process.env.EAS_BUILD_PROFILE!=='preview'||process.env.DARBI_LOCAL_PREVIEW!=='1'||process.env.EXPO_PUBLIC_DARBI_LOCAL_SERVER!=='1'){console.error('Darbi 0.9.1: production blocked. Only explicit local preview builds are allowed.');process.exit(1)}
console.log('Darbi: local test APK only; never enter real data.');
