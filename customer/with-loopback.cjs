const {withAndroidManifest,withDangerousMod}=require('expo/config-plugins');
const fs=require('node:fs');const path=require('node:path');
module.exports=function withLoopback(config){
 if(process.env.DARBI_LOCAL_PREVIEW!=='1')return config;
 config=withAndroidManifest(config,c=>{const a=c.modResults.manifest.application[0].$;a['android:networkSecurityConfig']='@xml/darbi_network_security';delete a['android:usesCleartextTraffic'];return c});
 return withDangerousMod(config,['android',async c=>{const dir=path.join(c.modRequest.platformProjectRoot,'app/src/main/res/xml');fs.mkdirSync(dir,{recursive:true});fs.writeFileSync(path.join(dir,'darbi_network_security.xml'),'<?xml version="1.0" encoding="utf-8"?><network-security-config><base-config cleartextTrafficPermitted="false"/><domain-config cleartextTrafficPermitted="true"><domain includeSubdomains="false">127.0.0.1</domain><domain includeSubdomains="false">localhost</domain></domain-config></network-security-config>');return c}]);
};
