var __defProp = Object.defineProperty;
var __export = (target2, all) => {
  for (var name in all)
    __defProp(target2, name, { get: all[name], enumerable: true });
};

// node_modules/@matrix-org/matrix-sdk-crypto-wasm/pkg/matrix_sdk_crypto_wasm_bg.js
var matrix_sdk_crypto_wasm_bg_exports = {};
__export(matrix_sdk_crypto_wasm_bg_exports, {
  Attachment: () => Attachment,
  BackupDecryptionKey: () => BackupDecryptionKey,
  BackupKeys: () => BackupKeys,
  BackupSecretsBundle: () => BackupSecretsBundle,
  Base64EncodedPkMessage: () => Base64EncodedPkMessage,
  BaseMigrationData: () => BaseMigrationData,
  BidirectionalCreationResult: () => BidirectionalCreationResult,
  CancelInfo: () => CancelInfo,
  CheckCode: () => CheckCode,
  CollectStrategy: () => CollectStrategy,
  CrossSigningBootstrapRequests: () => CrossSigningBootstrapRequests,
  CrossSigningKeyExport: () => CrossSigningKeyExport,
  CrossSigningStatus: () => CrossSigningStatus,
  Curve25519PublicKey: () => Curve25519PublicKey,
  Curve25519SecretKey: () => Curve25519SecretKey,
  DecryptedRoomEvent: () => DecryptedRoomEvent,
  DecryptedToDeviceEvent: () => DecryptedToDeviceEvent,
  DecryptionErrorCode: () => DecryptionErrorCode,
  DecryptionSettings: () => DecryptionSettings,
  DehydratedDevice: () => DehydratedDevice,
  DehydratedDeviceKey: () => DehydratedDeviceKey,
  DehydratedDevices: () => DehydratedDevices,
  Device: () => Device,
  DeviceId: () => DeviceId,
  DeviceKey: () => DeviceKey,
  DeviceKeyAlgorithm: () => DeviceKeyAlgorithm,
  DeviceKeyAlgorithmName: () => DeviceKeyAlgorithmName,
  DeviceKeyId: () => DeviceKeyId,
  DeviceKeyName: () => DeviceKeyName,
  DeviceLists: () => DeviceLists,
  Ecies: () => Ecies,
  Ed25519PublicKey: () => Ed25519PublicKey,
  Ed25519Signature: () => Ed25519Signature,
  Emoji: () => Emoji,
  EncryptedAttachment: () => EncryptedAttachment,
  EncryptionAlgorithm: () => EncryptionAlgorithm,
  EncryptionInfo: () => EncryptionInfo,
  EncryptionSettings: () => EncryptionSettings,
  EstablishedEcies: () => EstablishedEcies,
  EstablishedHpkeChannel: () => EstablishedHpkeChannel,
  EventId: () => EventId,
  HistoryVisibility: () => HistoryVisibility,
  HpkeCheckCode: () => HpkeCheckCode,
  HpkeRecipientChannel: () => HpkeRecipientChannel,
  HpkeRecipientCreationResult: () => HpkeRecipientCreationResult,
  HpkeSenderChannel: () => HpkeSenderChannel,
  HpkeSenderCreationResult: () => HpkeSenderCreationResult,
  IdentityKeys: () => IdentityKeys,
  InboundCreationResult: () => InboundCreationResult,
  InboundGroupSession: () => InboundGroupSession,
  InvalidToDeviceEvent: () => InvalidToDeviceEvent,
  KeysBackupRequest: () => KeysBackupRequest,
  KeysClaimRequest: () => KeysClaimRequest,
  KeysQueryRequest: () => KeysQueryRequest,
  KeysUploadRequest: () => KeysUploadRequest,
  LocalTrust: () => LocalTrust,
  LoggerLevel: () => LoggerLevel,
  MaybeSignature: () => MaybeSignature,
  MegolmDecryptionError: () => MegolmDecryptionError,
  MegolmV1BackupKey: () => MegolmV1BackupKey,
  Migration: () => Migration,
  Msc4108IntentData: () => Msc4108IntentData,
  Msc4388IntentData: () => Msc4388IntentData,
  OlmMachine: () => OlmMachine,
  OtherUserIdentity: () => OtherUserIdentity,
  OutboundCreationResult: () => OutboundCreationResult,
  OwnUserIdentity: () => OwnUserIdentity,
  PickledInboundGroupSession: () => PickledInboundGroupSession,
  PickledSession: () => PickledSession,
  PkDecryption: () => PkDecryption,
  PkEncryption: () => PkEncryption,
  PkMessage: () => PkMessage,
  PlainTextToDeviceEvent: () => PlainTextToDeviceEvent,
  ProcessedToDeviceEventType: () => ProcessedToDeviceEventType,
  PutDehydratedDeviceRequest: () => PutDehydratedDeviceRequest,
  Qr: () => Qr,
  QrCode: () => QrCode,
  QrCodeData: () => QrCodeData,
  QrCodeIntent: () => QrCodeIntent,
  QrCodeIntentData: () => QrCodeIntentData,
  QrCodeScan: () => QrCodeScan,
  QrState: () => QrState,
  RehydratedDevice: () => RehydratedDevice,
  RequestType: () => RequestType,
  RoomId: () => RoomId,
  RoomKeyCounts: () => RoomKeyCounts,
  RoomKeyImportResult: () => RoomKeyImportResult,
  RoomKeyInfo: () => RoomKeyInfo,
  RoomKeyWithheldInfo: () => RoomKeyWithheldInfo,
  RoomMessageRequest: () => RoomMessageRequest,
  RoomPendingKeyBundleDetails: () => RoomPendingKeyBundleDetails,
  RoomSettings: () => RoomSettings,
  Sas: () => Sas,
  SecretsBundle: () => SecretsBundle,
  ServerName: () => ServerName,
  ShieldColor: () => ShieldColor,
  ShieldState: () => ShieldState,
  ShieldStateCode: () => ShieldStateCode,
  Signature: () => Signature,
  SignatureState: () => SignatureState,
  SignatureUploadRequest: () => SignatureUploadRequest,
  SignatureVerification: () => SignatureVerification,
  Signatures: () => Signatures,
  StoreHandle: () => StoreHandle,
  StoredRoomKeyBundleData: () => StoredRoomKeyBundleData,
  ToDeviceEncryptionInfo: () => ToDeviceEncryptionInfo,
  ToDeviceRequest: () => ToDeviceRequest,
  ToDeviceUnableToDecryptInfo: () => ToDeviceUnableToDecryptInfo,
  ToDeviceUnableToDecryptReason: () => ToDeviceUnableToDecryptReason,
  Tracing: () => Tracing,
  TrustRequirement: () => TrustRequirement,
  UTDToDeviceEvent: () => UTDToDeviceEvent,
  UnidirectionalRecipientChannel: () => UnidirectionalRecipientChannel,
  UnidirectionalSenderChannel: () => UnidirectionalSenderChannel,
  UploadSigningKeysRequest: () => UploadSigningKeysRequest,
  UserDevices: () => UserDevices,
  UserId: () => UserId,
  VerificationMethod: () => VerificationMethod,
  VerificationRequest: () => VerificationRequest,
  VerificationRequestPhase: () => VerificationRequestPhase,
  Versions: () => Versions,
  __wbg_Error_208446807d0d1e30: () => __wbg_Error_208446807d0d1e30,
  __wbg_Number_ff192a72a0dcdf6d: () => __wbg_Number_ff192a72a0dcdf6d,
  __wbg_String_8564e559799eccda: () => __wbg_String_8564e559799eccda,
  __wbg_Window_07fa34a29239c63c: () => __wbg_Window_07fa34a29239c63c,
  __wbg_WorkerGlobalScope_90e4165658dde35e: () => __wbg_WorkerGlobalScope_90e4165658dde35e,
  __wbg___wbindgen_bigint_get_as_i64_11da4b52cd0aedef: () => __wbg___wbindgen_bigint_get_as_i64_11da4b52cd0aedef,
  __wbg___wbindgen_boolean_get_4f1baf9a00be3c74: () => __wbg___wbindgen_boolean_get_4f1baf9a00be3c74,
  __wbg___wbindgen_debug_string_f249a2a76caa9a55: () => __wbg___wbindgen_debug_string_f249a2a76caa9a55,
  __wbg___wbindgen_in_3f58a9d3b3a7eed2: () => __wbg___wbindgen_in_3f58a9d3b3a7eed2,
  __wbg___wbindgen_is_bigint_5fa10641e039d3ef: () => __wbg___wbindgen_is_bigint_5fa10641e039d3ef,
  __wbg___wbindgen_is_function_741ff2bb612836f5: () => __wbg___wbindgen_is_function_741ff2bb612836f5,
  __wbg___wbindgen_is_null_c22311b1cc228e3a: () => __wbg___wbindgen_is_null_c22311b1cc228e3a,
  __wbg___wbindgen_is_object_8b968c3ab8e96595: () => __wbg___wbindgen_is_object_8b968c3ab8e96595,
  __wbg___wbindgen_is_string_fc456fee5d3317de: () => __wbg___wbindgen_is_string_fc456fee5d3317de,
  __wbg___wbindgen_is_undefined_be5b34249ff1fc15: () => __wbg___wbindgen_is_undefined_be5b34249ff1fc15,
  __wbg___wbindgen_jsval_eq_38d7bfbe4cc84039: () => __wbg___wbindgen_jsval_eq_38d7bfbe4cc84039,
  __wbg___wbindgen_jsval_loose_eq_b2f214e2e4b30e36: () => __wbg___wbindgen_jsval_loose_eq_b2f214e2e4b30e36,
  __wbg___wbindgen_number_get_934b640d0889af78: () => __wbg___wbindgen_number_get_934b640d0889af78,
  __wbg___wbindgen_string_get_7ce8eee7fd327545: () => __wbg___wbindgen_string_get_7ce8eee7fd327545,
  __wbg___wbindgen_throw_4c88d8bf264fd984: () => __wbg___wbindgen_throw_4c88d8bf264fd984,
  __wbg__wbg_cb_unref_09736879a3f67559: () => __wbg__wbg_cb_unref_09736879a3f67559,
  __wbg_abort_75a93bc755ef5425: () => __wbg_abort_75a93bc755ef5425,
  __wbg_add_7e9bd3b787a1cfb0: () => __wbg_add_7e9bd3b787a1cfb0,
  __wbg_add_c133d31369f0ece2: () => __wbg_add_c133d31369f0ece2,
  __wbg_at_3e5065dbded96e2e: () => __wbg_at_3e5065dbded96e2e,
  __wbg_backupkeys_new: () => __wbg_backupkeys_new,
  __wbg_bound_342c3f3a09345adb: () => __wbg_bound_342c3f3a09345adb,
  __wbg_call_275b78b3b6520b92: () => __wbg_call_275b78b3b6520b92,
  __wbg_call_40b008ba32f73991: () => __wbg_call_40b008ba32f73991,
  __wbg_call_a410eb4b59ed5965: () => __wbg_call_a410eb4b59ed5965,
  __wbg_call_fc92fee6137d452d: () => __wbg_call_fc92fee6137d452d,
  __wbg_clearTimeout_3629d6209dfcc46e: () => __wbg_clearTimeout_3629d6209dfcc46e,
  __wbg_clear_507b74bbfa06114d: () => __wbg_clear_507b74bbfa06114d,
  __wbg_close_70d38255291ae4c8: () => __wbg_close_70d38255291ae4c8,
  __wbg_code_5e0bc002c38697e5: () => __wbg_code_5e0bc002c38697e5,
  __wbg_commit_ab1840683155284a: () => __wbg_commit_ab1840683155284a,
  __wbg_continue_f3fd6e38b5fffdad: () => __wbg_continue_f3fd6e38b5fffdad,
  __wbg_count_055123cf8c14abbd: () => __wbg_count_055123cf8c14abbd,
  __wbg_count_e2319028fdda4bd5: () => __wbg_count_e2319028fdda4bd5,
  __wbg_createIndex_40dc5bd2e5a23975: () => __wbg_createIndex_40dc5bd2e5a23975,
  __wbg_createIndex_b013acc42b756c6b: () => __wbg_createIndex_b013acc42b756c6b,
  __wbg_createObjectStore_f7cf854ebb8a2b7f: () => __wbg_createObjectStore_f7cf854ebb8a2b7f,
  __wbg_crosssigningbootstraprequests_new: () => __wbg_crosssigningbootstraprequests_new,
  __wbg_crosssigningkeyexport_new: () => __wbg_crosssigningkeyexport_new,
  __wbg_crosssigningstatus_new: () => __wbg_crosssigningstatus_new,
  __wbg_crypto_23f565a907d30078: () => __wbg_crypto_23f565a907d30078,
  __wbg_debug_29e5044b8c3730bb: () => __wbg_debug_29e5044b8c3730bb,
  __wbg_debug_2c140c53c812db8c: () => __wbg_debug_2c140c53c812db8c,
  __wbg_decryptedroomevent_new: () => __wbg_decryptedroomevent_new,
  __wbg_decryptedtodeviceevent_new: () => __wbg_decryptedtodeviceevent_new,
  __wbg_dehydrateddevice_new: () => __wbg_dehydrateddevice_new,
  __wbg_dehydrateddevicekey_new: () => __wbg_dehydrateddevicekey_new,
  __wbg_deleteObjectStore_e6e047655c2a2021: () => __wbg_deleteObjectStore_e6e047655c2a2021,
  __wbg_delete_6fb8a5a31e020bfb: () => __wbg_delete_6fb8a5a31e020bfb,
  __wbg_delete_a1677b105dc0626e: () => __wbg_delete_a1677b105dc0626e,
  __wbg_device_new: () => __wbg_device_new,
  __wbg_deviceid_new: () => __wbg_deviceid_new,
  __wbg_devicekey_new: () => __wbg_devicekey_new,
  __wbg_devicekeyid_new: () => __wbg_devicekeyid_new,
  __wbg_done_57e08d0be6e30c02: () => __wbg_done_57e08d0be6e30c02,
  __wbg_emoji_new: () => __wbg_emoji_new,
  __wbg_encryptedattachment_new: () => __wbg_encryptedattachment_new,
  __wbg_encryptioninfo_new: () => __wbg_encryptioninfo_new,
  __wbg_entries_54196278ac45dd71: () => __wbg_entries_54196278ac45dd71,
  __wbg_entries_7bb1459bd9b5c2b9: () => __wbg_entries_7bb1459bd9b5c2b9,
  __wbg_error_029b9735617abe23: () => __wbg_error_029b9735617abe23,
  __wbg_error_757e9472f8410341: () => __wbg_error_757e9472f8410341,
  __wbg_error_d1fc0193610e0e39: () => __wbg_error_d1fc0193610e0e39,
  __wbg_error_f3117e880388aeb3: () => __wbg_error_f3117e880388aeb3,
  __wbg_from_eac91875c8a5ffa4: () => __wbg_from_eac91875c8a5ffa4,
  __wbg_getAllKeys_60c555bbca75b952: () => __wbg_getAllKeys_60c555bbca75b952,
  __wbg_getAllKeys_f22cbedeec86b411: () => __wbg_getAllKeys_f22cbedeec86b411,
  __wbg_getAll_7c588d26e2a82148: () => __wbg_getAll_7c588d26e2a82148,
  __wbg_getAll_a796ae61defb3c7f: () => __wbg_getAll_a796ae61defb3c7f,
  __wbg_getAll_c05b5d2b3a6c4683: () => __wbg_getAll_c05b5d2b3a6c4683,
  __wbg_getAll_fd2f81391609135a: () => __wbg_getAll_fd2f81391609135a,
  __wbg_getRandomValues_19b7c67932c07470: () => __wbg_getRandomValues_19b7c67932c07470,
  __wbg_getRandomValues_8b6f1f663e6f188d: () => __wbg_getRandomValues_8b6f1f663e6f188d,
  __wbg_getRandomValues_d2908e0b99612b91: () => __wbg_getRandomValues_d2908e0b99612b91,
  __wbg_getTime_edc91481cbc4cd78: () => __wbg_getTime_edc91481cbc4cd78,
  __wbg_get_2080c49015e35254: () => __wbg_get_2080c49015e35254,
  __wbg_get_3e7d0feae205d645: () => __wbg_get_3e7d0feae205d645,
  __wbg_get_4fb2239603ad3127: () => __wbg_get_4fb2239603ad3127,
  __wbg_get_635eea311fa1a291: () => __wbg_get_635eea311fa1a291,
  __wbg_get_d7176cfb76d71114: () => __wbg_get_d7176cfb76d71114,
  __wbg_get_unchecked_e6325ad374eff861: () => __wbg_get_unchecked_e6325ad374eff861,
  __wbg_get_with_ref_key_fc601247060b7204: () => __wbg_get_with_ref_key_fc601247060b7204,
  __wbg_global_8aaedc2216e5560c: () => __wbg_global_8aaedc2216e5560c,
  __wbg_inboundgroupsession_new: () => __wbg_inboundgroupsession_new,
  __wbg_index_2e86e1bb441793d5: () => __wbg_index_2e86e1bb441793d5,
  __wbg_indexedDB_1b567955abab7bb0: () => __wbg_indexedDB_1b567955abab7bb0,
  __wbg_indexedDB_26307da63b55488b: () => __wbg_indexedDB_26307da63b55488b,
  __wbg_indexedDB_63767c680dadc9a7: () => __wbg_indexedDB_63767c680dadc9a7,
  __wbg_info_a02f699f5146f019: () => __wbg_info_a02f699f5146f019,
  __wbg_info_ef9e889444913d2f: () => __wbg_info_ef9e889444913d2f,
  __wbg_instanceof_ArrayBuffer_12cdaa4161423e6b: () => __wbg_instanceof_ArrayBuffer_12cdaa4161423e6b,
  __wbg_instanceof_CursorSys_c7c8e78d3fc80edb: () => __wbg_instanceof_CursorSys_c7c8e78d3fc80edb,
  __wbg_instanceof_DomException_b0152473e22fa2bf: () => __wbg_instanceof_DomException_b0152473e22fa2bf,
  __wbg_instanceof_Error_74e3cca0c4a69161: () => __wbg_instanceof_Error_74e3cca0c4a69161,
  __wbg_instanceof_IdbCursor_3ce1d10ae0ff0d98: () => __wbg_instanceof_IdbCursor_3ce1d10ae0ff0d98,
  __wbg_instanceof_IdbDatabase_3fd78b576d374c8e: () => __wbg_instanceof_IdbDatabase_3fd78b576d374c8e,
  __wbg_instanceof_IdbOpenDbRequest_302eb3a40ed4cc32: () => __wbg_instanceof_IdbOpenDbRequest_302eb3a40ed4cc32,
  __wbg_instanceof_IdbRequest_b569d50ff3c32e39: () => __wbg_instanceof_IdbRequest_b569d50ff3c32e39,
  __wbg_instanceof_Map_0b4fc8b62e73f163: () => __wbg_instanceof_Map_0b4fc8b62e73f163,
  __wbg_instanceof_Promise_59148c6049d0e3a0: () => __wbg_instanceof_Promise_59148c6049d0e3a0,
  __wbg_instanceof_Uint8Array_d7aeb0dcb3108fea: () => __wbg_instanceof_Uint8Array_d7aeb0dcb3108fea,
  __wbg_invalidtodeviceevent_new: () => __wbg_invalidtodeviceevent_new,
  __wbg_isArray_181eee9e42397260: () => __wbg_isArray_181eee9e42397260,
  __wbg_isArray_bcf1376d0d732d08: () => __wbg_isArray_bcf1376d0d732d08,
  __wbg_isSafeInteger_1a35ba4d31e71d38: () => __wbg_isSafeInteger_1a35ba4d31e71d38,
  __wbg_item_36ddcb6117fb7532: () => __wbg_item_36ddcb6117fb7532,
  __wbg_iterator_e4c5e8f68ada7b58: () => __wbg_iterator_e4c5e8f68ada7b58,
  __wbg_key_6e6cd11010a229d7: () => __wbg_key_6e6cd11010a229d7,
  __wbg_keysbackuprequest_new: () => __wbg_keysbackuprequest_new,
  __wbg_keysclaimrequest_new: () => __wbg_keysclaimrequest_new,
  __wbg_keysqueryrequest_new: () => __wbg_keysqueryrequest_new,
  __wbg_keysuploadrequest_new: () => __wbg_keysuploadrequest_new,
  __wbg_length_186163212ffe79c3: () => __wbg_length_186163212ffe79c3,
  __wbg_length_1e6e6766bd656de2: () => __wbg_length_1e6e6766bd656de2,
  __wbg_length_b03a0fabb109b1e9: () => __wbg_length_b03a0fabb109b1e9,
  __wbg_lowerBound_1d3efa163ac6dcce: () => __wbg_lowerBound_1d3efa163ac6dcce,
  __wbg_maybesignature_new: () => __wbg_maybesignature_new,
  __wbg_megolmdecryptionerror_new: () => __wbg_megolmdecryptionerror_new,
  __wbg_message_43d8c8f1d543a349: () => __wbg_message_43d8c8f1d543a349,
  __wbg_message_fc58bc095885b5e5: () => __wbg_message_fc58bc095885b5e5,
  __wbg_msCrypto_d5f06fad6bf1409b: () => __wbg_msCrypto_d5f06fad6bf1409b,
  __wbg_name_7d5a865f2ff82e44: () => __wbg_name_7d5a865f2ff82e44,
  __wbg_new_13de428334042d26: () => __wbg_new_13de428334042d26,
  __wbg_new_37eb45aaf5eeb820: () => __wbg_new_37eb45aaf5eeb820,
  __wbg_new_3e95cd7386bb9a6c: () => __wbg_new_3e95cd7386bb9a6c,
  __wbg_new_605dcf5f05f590ff: () => __wbg_new_605dcf5f05f590ff,
  __wbg_new_7075786089b89c5e: () => __wbg_new_7075786089b89c5e,
  __wbg_new_787b9fb330d55d78: () => __wbg_new_787b9fb330d55d78,
  __wbg_new_ba40181b3f24ac80: () => __wbg_new_ba40181b3f24ac80,
  __wbg_new_bb74001155cb8ca8: () => __wbg_new_bb74001155cb8ca8,
  __wbg_new_cd4348290afae586: () => __wbg_new_cd4348290afae586,
  __wbg_new_from_slice_b8daf545a41c6aa0: () => __wbg_new_from_slice_b8daf545a41c6aa0,
  __wbg_new_typed_e09da9dae6ee5935: () => __wbg_new_typed_e09da9dae6ee5935,
  __wbg_new_with_length_01b143a7e5dd5a3e: () => __wbg_new_with_length_01b143a7e5dd5a3e,
  __wbg_new_with_length_24161050e5bc0bf4: () => __wbg_new_with_length_24161050e5bc0bf4,
  __wbg_next_178c1651c11432b3: () => __wbg_next_178c1651c11432b3,
  __wbg_next_af5ac6a08bb0a717: () => __wbg_next_af5ac6a08bb0a717,
  __wbg_node_86166ff8ce1f2002: () => __wbg_node_86166ff8ce1f2002,
  __wbg_now_463ac581d2fc7ea3: () => __wbg_now_463ac581d2fc7ea3,
  __wbg_now_e7c6795a7f81e10f: () => __wbg_now_e7c6795a7f81e10f,
  __wbg_objectStoreNames_2b913d9b7111553d: () => __wbg_objectStoreNames_2b913d9b7111553d,
  __wbg_objectStore_a2b5ae038954c7ba: () => __wbg_objectStore_a2b5ae038954c7ba,
  __wbg_oldVersion_c9664e93ad7fc373: () => __wbg_oldVersion_c9664e93ad7fc373,
  __wbg_olmmachine_new: () => __wbg_olmmachine_new,
  __wbg_openCursor_38116078b165e7e2: () => __wbg_openCursor_38116078b165e7e2,
  __wbg_openCursor_51d29a845db79e58: () => __wbg_openCursor_51d29a845db79e58,
  __wbg_openCursor_e4d631a4d47979df: () => __wbg_openCursor_e4d631a4d47979df,
  __wbg_open_0b7832f51fde5a5f: () => __wbg_open_0b7832f51fde5a5f,
  __wbg_open_76c6f562f13bdcfd: () => __wbg_open_76c6f562f13bdcfd,
  __wbg_otheruseridentity_new: () => __wbg_otheruseridentity_new,
  __wbg_ownuseridentity_new: () => __wbg_ownuseridentity_new,
  __wbg_parse_c3f72b5a24f83c01: () => __wbg_parse_c3f72b5a24f83c01,
  __wbg_performance_7e4e4494fdc9d07a: () => __wbg_performance_7e4e4494fdc9d07a,
  __wbg_pickledinboundgroupsession_unwrap: () => __wbg_pickledinboundgroupsession_unwrap,
  __wbg_pickledsession_unwrap: () => __wbg_pickledsession_unwrap,
  __wbg_plaintexttodeviceevent_new: () => __wbg_plaintexttodeviceevent_new,
  __wbg_process_91f425a63f58e399: () => __wbg_process_91f425a63f58e399,
  __wbg_prototypesetcall_13162965d1fe7aa3: () => __wbg_prototypesetcall_13162965d1fe7aa3,
  __wbg_prototypesetcall_e760fe902661189e: () => __wbg_prototypesetcall_e760fe902661189e,
  __wbg_push_c9f4893fc209f768: () => __wbg_push_c9f4893fc209f768,
  __wbg_put_45e63ad2e48de8d7: () => __wbg_put_45e63ad2e48de8d7,
  __wbg_putdehydrateddevicerequest_new: () => __wbg_putdehydrateddevicerequest_new,
  __wbg_qr_new: () => __wbg_qr_new,
  __wbg_queueMicrotask_1e8503a8a690f0a3: () => __wbg_queueMicrotask_1e8503a8a690f0a3,
  __wbg_queueMicrotask_4a1a4d8dd332373b: () => __wbg_queueMicrotask_4a1a4d8dd332373b,
  __wbg_randomFillSync_34b023059e3363de: () => __wbg_randomFillSync_34b023059e3363de,
  __wbg_readyState_b4dcdb879aa432f4: () => __wbg_readyState_b4dcdb879aa432f4,
  __wbg_rehydrateddevice_new: () => __wbg_rehydrateddevice_new,
  __wbg_request_381b2b1ec16a3abd: () => __wbg_request_381b2b1ec16a3abd,
  __wbg_request_85a1c5877f6db719: () => __wbg_request_85a1c5877f6db719,
  __wbg_require_9a7d8cc2e1d275c0: () => __wbg_require_9a7d8cc2e1d275c0,
  __wbg_resolve_dbf78ab4942478b0: () => __wbg_resolve_dbf78ab4942478b0,
  __wbg_result_11a492b710594c52: () => __wbg_result_11a492b710594c52,
  __wbg_roomid_unwrap: () => __wbg_roomid_unwrap,
  __wbg_roomkeycounts_new: () => __wbg_roomkeycounts_new,
  __wbg_roomkeyimportresult_new: () => __wbg_roomkeyimportresult_new,
  __wbg_roomkeyinfo_new: () => __wbg_roomkeyinfo_new,
  __wbg_roomkeywithheldinfo_new: () => __wbg_roomkeywithheldinfo_new,
  __wbg_roommessagerequest_new: () => __wbg_roommessagerequest_new,
  __wbg_roompendingkeybundledetails_new: () => __wbg_roompendingkeybundledetails_new,
  __wbg_roomsettings_new: () => __wbg_roomsettings_new,
  __wbg_sas_new: () => __wbg_sas_new,
  __wbg_secretsbundle_new: () => __wbg_secretsbundle_new,
  __wbg_setTimeout_fbd69c6576710fc6: () => __wbg_setTimeout_fbd69c6576710fc6,
  __wbg_set_73c19cb1874a7da4: () => __wbg_set_73c19cb1874a7da4,
  __wbg_set_8282f7e0d2d01336: () => __wbg_set_8282f7e0d2d01336,
  __wbg_set_d2d33b52458e984a: () => __wbg_set_d2d33b52458e984a,
  __wbg_set_e4b9a833d288759a: () => __wbg_set_e4b9a833d288759a,
  __wbg_set_onabort_7ebb01d240653002: () => __wbg_set_onabort_7ebb01d240653002,
  __wbg_set_oncomplete_0d4e18f44844f3be: () => __wbg_set_oncomplete_0d4e18f44844f3be,
  __wbg_set_onerror_01c46f9c43941951: () => __wbg_set_onerror_01c46f9c43941951,
  __wbg_set_onerror_d0d22f3fd04b6cdf: () => __wbg_set_onerror_d0d22f3fd04b6cdf,
  __wbg_set_onsuccess_8fa3ed2b93e36cae: () => __wbg_set_onsuccess_8fa3ed2b93e36cae,
  __wbg_set_onupgradeneeded_e977e06888863122: () => __wbg_set_onupgradeneeded_e977e06888863122,
  __wbg_set_unique_159bd0de51da86c3: () => __wbg_set_unique_159bd0de51da86c3,
  __wbg_set_wasm: () => __wbg_set_wasm,
  __wbg_signatures_new: () => __wbg_signatures_new,
  __wbg_signatureuploadrequest_new: () => __wbg_signatureuploadrequest_new,
  __wbg_signatureverification_new: () => __wbg_signatureverification_new,
  __wbg_stack_575c4e0918581b9c: () => __wbg_stack_575c4e0918581b9c,
  __wbg_static_accessor_GLOBAL_THIS_003ee833af9699fc: () => __wbg_static_accessor_GLOBAL_THIS_003ee833af9699fc,
  __wbg_static_accessor_GLOBAL_e4293fb22cbe77da: () => __wbg_static_accessor_GLOBAL_e4293fb22cbe77da,
  __wbg_static_accessor_SELF_53bb20457401453d: () => __wbg_static_accessor_SELF_53bb20457401453d,
  __wbg_static_accessor_WINDOW_b5e0810bfecb7feb: () => __wbg_static_accessor_WINDOW_b5e0810bfecb7feb,
  __wbg_storedroomkeybundledata_new: () => __wbg_storedroomkeybundledata_new,
  __wbg_storehandle_new: () => __wbg_storehandle_new,
  __wbg_stringify_0a0fbf2ef722380a: () => __wbg_stringify_0a0fbf2ef722380a,
  __wbg_subarray_58f388a9247ac0bb: () => __wbg_subarray_58f388a9247ac0bb,
  __wbg_target_e5cd9c7aa87dd8df: () => __wbg_target_e5cd9c7aa87dd8df,
  __wbg_then_656f253a5dd7d8ea: () => __wbg_then_656f253a5dd7d8ea,
  __wbg_then_e3f7f2d365708be8: () => __wbg_then_e3f7f2d365708be8,
  __wbg_toString_55ffdf586349746b: () => __wbg_toString_55ffdf586349746b,
  __wbg_todevicerequest_new: () => __wbg_todevicerequest_new,
  __wbg_transaction_a26f26d9d5badcda: () => __wbg_transaction_a26f26d9d5badcda,
  __wbg_transaction_a33b157a857a5e54: () => __wbg_transaction_a33b157a857a5e54,
  __wbg_transaction_f9e5d72d1bce352d: () => __wbg_transaction_f9e5d72d1bce352d,
  __wbg_transaction_fb5a16687a15ecec: () => __wbg_transaction_fb5a16687a15ecec,
  __wbg_update_ac07597f57f87fcf: () => __wbg_update_ac07597f57f87fcf,
  __wbg_upperBound_6d2c4c5ea226343c: () => __wbg_upperBound_6d2c4c5ea226343c,
  __wbg_userdevices_new: () => __wbg_userdevices_new,
  __wbg_userid_new: () => __wbg_userid_new,
  __wbg_userid_unwrap: () => __wbg_userid_unwrap,
  __wbg_utdtodeviceevent_new: () => __wbg_utdtodeviceevent_new,
  __wbg_value_e0f328965e184931: () => __wbg_value_e0f328965e184931,
  __wbg_value_fee1bb7efea77e71: () => __wbg_value_fee1bb7efea77e71,
  __wbg_values_77c8584c0b5a33f5: () => __wbg_values_77c8584c0b5a33f5,
  __wbg_verificationrequest_new: () => __wbg_verificationrequest_new,
  __wbg_version_81e41cb5f0fb67a4: () => __wbg_version_81e41cb5f0fb67a4,
  __wbg_versions_6e128a981b0df859: () => __wbg_versions_6e128a981b0df859,
  __wbg_warn_228ff2257384d295: () => __wbg_warn_228ff2257384d295,
  __wbg_warn_3418d951bf7618d2: () => __wbg_warn_3418d951bf7618d2,
  __wbindgen_generic_0000000000000001: () => __wbindgen_generic_0000000000000001,
  __wbindgen_generic_0000000000000002: () => __wbindgen_generic_0000000000000002,
  __wbindgen_generic_0000000000000003: () => __wbindgen_generic_0000000000000003,
  __wbindgen_generic_0000000000000004: () => __wbindgen_generic_0000000000000004,
  __wbindgen_generic_0000000000000005: () => __wbindgen_generic_0000000000000005,
  __wbindgen_generic_0000000000000006: () => __wbindgen_generic_0000000000000006,
  __wbindgen_generic_0000000000000007: () => __wbindgen_generic_0000000000000007,
  __wbindgen_generic_0000000000000008: () => __wbindgen_generic_0000000000000008,
  __wbindgen_generic_0000000000000009: () => __wbindgen_generic_0000000000000009,
  __wbindgen_generic_000000000000000a: () => __wbindgen_generic_000000000000000a,
  __wbindgen_init_externref_table: () => __wbindgen_init_externref_table,
  getVersions: () => getVersions,
  start: () => start
});
var Attachment = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    AttachmentFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_attachment_free(ptr, 0);
  }
  /**
   * Decrypt an `EncryptedAttachment`.
   *
   * The encrypted attachment can be created manually, or from the
   * `encrypt` method.
   *
   * **Warning**: The encrypted attachment can be used only
   * **once**! The encrypted data will still be present, but the
   * media encryption info (which contain secrets) will be
   * destroyed. It is still possible to get a JSON-encoded backup
   * by calling `EncryptedAttachment.mediaEncryptionInfo`.
   * @param {EncryptedAttachment} attachment
   * @returns {Uint8Array}
   */
  static decrypt(attachment) {
    _assertClass(attachment, EncryptedAttachment);
    const ret = wasm.attachment_decrypt(attachment.__wbg_ptr);
    if (ret[3]) {
      throw takeFromExternrefTable0(ret[2]);
    }
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
  /**
   * Encrypt the content of the `Uint8Array`.
   *
   * It produces an `EncryptedAttachment`, which can be used to
   * retrieve the media encryption information, or the encrypted
   * data.
   * @param {Uint8Array | number[]} array
   * @returns {EncryptedAttachment}
   */
  static encrypt(array) {
    const ptr0 = passArray8ToWasm0(array, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.attachment_encrypt(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return EncryptedAttachment.__wrap(ret[0]);
  }
};
if (Symbol.dispose) Attachment.prototype[Symbol.dispose] = Attachment.prototype.free;
var BackupDecryptionKey = class _BackupDecryptionKey {
  static __wrap(ptr) {
    const obj = Object.create(_BackupDecryptionKey.prototype);
    obj.__wbg_ptr = ptr;
    BackupDecryptionKeyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    BackupDecryptionKeyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_backupdecryptionkey_free(ptr, 0);
  }
  /**
   * Create a new random [`BackupDecryptionKey`].
   * @returns {BackupDecryptionKey}
   */
  static createRandomKey() {
    const ret = wasm.backupdecryptionkey_createRandomKey();
    return _BackupDecryptionKey.__wrap(ret);
  }
  /**
   * Try to decrypt a message that was encrypted using the public part of the
   * backup key.
   * @param {string} ephemeral_key
   * @param {string} mac
   * @param {string} ciphertext
   * @returns {string}
   */
  decryptV1(ephemeral_key, mac, ciphertext) {
    let deferred5_0;
    let deferred5_1;
    try {
      let ptr0, len0, ptr1, len1, ptr2, len2;
      try {
        ptr0 = passStringToWasm0(ephemeral_key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len0 = WASM_VECTOR_LEN;
        ptr1 = passStringToWasm0(mac, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len1 = WASM_VECTOR_LEN;
        ptr2 = passStringToWasm0(ciphertext, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len2 = WASM_VECTOR_LEN;
      } catch (e) {
        if (ptr2) {
          wasm.__wbindgen_free(ptr2, len2 * 1, 1);
        }
        if (ptr1) {
          wasm.__wbindgen_free(ptr1, len1 * 1, 1);
        }
        if (ptr0) {
          wasm.__wbindgen_free(ptr0, len0 * 1, 1);
        }
        throw e;
      }
      const ret = wasm.backupdecryptionkey_decryptV1(this.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2);
      var ptr4 = ret[0];
      var len4 = ret[1];
      if (ret[3]) {
        ptr4 = 0;
        len4 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred5_0 = ptr4;
      deferred5_1 = len4;
      return getStringFromWasm0(ptr4, len4);
    } finally {
      wasm.__wbindgen_free(deferred5_0, deferred5_1, 1);
    }
  }
  /**
   * Try to create a [`BackupDecryptionKey`] from a base 64 encoded string.
   * @param {string} key
   * @returns {BackupDecryptionKey}
   */
  static fromBase64(key) {
    const ptr0 = passStringToWasm0(key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.backupdecryptionkey_fromBase64(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _BackupDecryptionKey.__wrap(ret[0]);
  }
  /**
   * Get the public part of the backup key.
   * @returns {MegolmV1BackupKey}
   */
  get megolmV1PublicKey() {
    const ret = wasm.backupdecryptionkey_megolmV1PublicKey(this.__wbg_ptr);
    return MegolmV1BackupKey.__wrap(ret);
  }
  /**
   * Convert the backup decryption key to a base 64 encoded string.
   * @returns {string}
   */
  toBase64() {
    const ret = wasm.backupdecryptionkey_toBase64(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) BackupDecryptionKey.prototype[Symbol.dispose] = BackupDecryptionKey.prototype.free;
var BackupKeys = class _BackupKeys {
  static __wrap(ptr) {
    const obj = Object.create(_BackupKeys.prototype);
    obj.__wbg_ptr = ptr;
    BackupKeysFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    BackupKeysFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_backupkeys_free(ptr, 0);
  }
  /**
   * The key used to decrypt backed up room keys, encoded as base64
   *
   * @deprecated Use `BackupKeys.decryptionKey.toBase64()`
   * @returns {string | undefined}
   */
  get decryptionKeyBase64() {
    const ret = wasm.backupkeys_decryptionKeyBase64(this.__wbg_ptr);
    return ret;
  }
  /**
   * The version that we are using for backups.
   * @returns {string | undefined}
   */
  get backupVersion() {
    const ret = wasm.__wbg_get_backupkeys_backupVersion(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The key used to decrypt backed up room keys
   * @returns {BackupDecryptionKey | undefined}
   */
  get decryptionKey() {
    const ret = wasm.__wbg_get_backupkeys_decryptionKey(this.__wbg_ptr);
    return ret === 0 ? void 0 : BackupDecryptionKey.__wrap(ret);
  }
  /**
   * The version that we are using for backups.
   * @param {string | null} [arg0]
   */
  set backupVersion(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_backupkeys_backupVersion(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The key used to decrypt backed up room keys
   * @param {BackupDecryptionKey | null} [arg0]
   */
  set decryptionKey(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, BackupDecryptionKey);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_backupkeys_decryptionKey(this.__wbg_ptr, ptr0);
  }
};
if (Symbol.dispose) BackupKeys.prototype[Symbol.dispose] = BackupKeys.prototype.free;
var BackupSecretsBundle = class _BackupSecretsBundle {
  static __wrap(ptr) {
    const obj = Object.create(_BackupSecretsBundle.prototype);
    obj.__wbg_ptr = ptr;
    BackupSecretsBundleFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    BackupSecretsBundleFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_backupsecretsbundle_free(ptr, 0);
  }
  /**
   * The backup version which this backup decryption key is used with.
   * @returns {string}
   */
  get backup_version() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_backupsecretsbundle_backup_version(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The backup decryption key, encoded as unpadded base64.
   * @returns {string}
   */
  get key() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_backupsecretsbundle_key(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The backup version which this backup decryption key is used with.
   * @param {string} arg0
   */
  set backup_version(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_backupsecretsbundle_backup_version(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The backup decryption key, encoded as unpadded base64.
   * @param {string} arg0
   */
  set key(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_backupsecretsbundle_key(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) BackupSecretsBundle.prototype[Symbol.dispose] = BackupSecretsBundle.prototype.free;
var Base64EncodedPkMessage = class _Base64EncodedPkMessage {
  static __wrap(ptr) {
    const obj = Object.create(_Base64EncodedPkMessage.prototype);
    obj.__wbg_ptr = ptr;
    Base64EncodedPkMessageFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    Base64EncodedPkMessageFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_base64encodedpkmessage_free(ptr, 0);
  }
  /**
   * Creates a new base64-encoded encrypted message from its parts.
   * @param {string} ciphertext
   * @param {string} mac
   * @param {string} ephemeral_key
   */
  constructor(ciphertext, mac, ephemeral_key) {
    let ptr0, len0, ptr1, len1, ptr2, len2;
    try {
      ptr0 = passStringToWasm0(ciphertext, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passStringToWasm0(mac, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      ptr2 = passStringToWasm0(ephemeral_key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len2 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr2) {
        wasm.__wbindgen_free(ptr2, len2 * 1, 1);
      }
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.base64encodedpkmessage_new(ptr0, len0, ptr1, len1, ptr2, len2);
    this.__wbg_ptr = ret;
    Base64EncodedPkMessageFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * The base64-encoded ciphertext.
   * @returns {string}
   */
  get ciphertext() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_base64encodedpkmessage_ciphertext(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The base64-encoded ephemeral public key.
   * @returns {string}
   */
  get ephemeralKey() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_base64encodedpkmessage_ephemeralKey(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The base64-encoded message authentication code (MAC).
   * @returns {string}
   */
  get mac() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_base64encodedpkmessage_mac(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The base64-encoded ciphertext.
   * @param {string} arg0
   */
  set ciphertext(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_base64encodedpkmessage_ciphertext(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The base64-encoded ephemeral public key.
   * @param {string} arg0
   */
  set ephemeralKey(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_base64encodedpkmessage_ephemeralKey(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The base64-encoded message authentication code (MAC).
   * @param {string} arg0
   */
  set mac(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_base64encodedpkmessage_mac(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) Base64EncodedPkMessage.prototype[Symbol.dispose] = Base64EncodedPkMessage.prototype.free;
var BaseMigrationData = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    BaseMigrationDataFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_basemigrationdata_free(ptr, 0);
  }
  /**
   * Create a new `BaseMigrationData` with default values.
   */
  constructor() {
    const ret = wasm.basemigrationdata_new();
    this.__wbg_ptr = ret;
    BaseMigrationDataFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * The backup recovery key, as a base64-encoded string.
   * @returns {string | undefined}
   */
  get backupRecoveryKey() {
    const ret = wasm.__wbg_get_basemigrationdata_backupRecoveryKey(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The backup version that is currently active.
   * @returns {string | undefined}
   */
  get backupVersion() {
    const ret = wasm.__wbg_get_basemigrationdata_backupVersion(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The device ID of the account owner.
   * @returns {DeviceId | undefined}
   */
  get deviceId() {
    const ret = wasm.__wbg_get_basemigrationdata_deviceId(this.__wbg_ptr);
    return ret === 0 ? void 0 : DeviceId.__wrap(ret);
  }
  /**
   * The pickle string holding the Olm Account, as returned by
   * `olm_pickle_account` in libolm.
   * @returns {string}
   */
  get pickledAccount() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_basemigrationdata_pickledAccount(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The private, base64-encoded, master cross-signing key.
   * @returns {string | undefined}
   */
  get privateCrossSigningMasterKey() {
    const ret = wasm.__wbg_get_basemigrationdata_privateCrossSigningMasterKey(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The private, base64-encoded, self-signing key.
   * @returns {string | undefined}
   */
  get privateCrossSigningSelfSigningKey() {
    const ret = wasm.__wbg_get_basemigrationdata_privateCrossSigningSelfSigningKey(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The private, base64-encoded, user-signing key.
   * @returns {string | undefined}
   */
  get privateCrossSigningUserSigningKey() {
    const ret = wasm.__wbg_get_basemigrationdata_privateCrossSigningUserSigningKey(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The user id of the account owner.
   * @returns {UserId | undefined}
   */
  get userId() {
    const ret = wasm.__wbg_get_basemigrationdata_userId(this.__wbg_ptr);
    return ret === 0 ? void 0 : UserId.__wrap(ret);
  }
  /**
   * The backup recovery key, as a base64-encoded string.
   * @param {string | null} [arg0]
   */
  set backupRecoveryKey(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_basemigrationdata_backupRecoveryKey(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The backup version that is currently active.
   * @param {string | null} [arg0]
   */
  set backupVersion(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_basemigrationdata_backupVersion(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The device ID of the account owner.
   * @param {DeviceId | null} [arg0]
   */
  set deviceId(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, DeviceId);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_basemigrationdata_deviceId(this.__wbg_ptr, ptr0);
  }
  /**
   * The pickle string holding the Olm Account, as returned by
   * `olm_pickle_account` in libolm.
   * @param {string} arg0
   */
  set pickledAccount(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_basemigrationdata_pickledAccount(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The private, base64-encoded, master cross-signing key.
   * @param {string | null} [arg0]
   */
  set privateCrossSigningMasterKey(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_basemigrationdata_privateCrossSigningMasterKey(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The private, base64-encoded, self-signing key.
   * @param {string | null} [arg0]
   */
  set privateCrossSigningSelfSigningKey(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_basemigrationdata_privateCrossSigningSelfSigningKey(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The private, base64-encoded, user-signing key.
   * @param {string | null} [arg0]
   */
  set privateCrossSigningUserSigningKey(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_basemigrationdata_privateCrossSigningUserSigningKey(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The user id of the account owner.
   * @param {UserId | null} [arg0]
   */
  set userId(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, UserId);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_basemigrationdata_userId(this.__wbg_ptr, ptr0);
  }
};
if (Symbol.dispose) BaseMigrationData.prototype[Symbol.dispose] = BaseMigrationData.prototype.free;
var BidirectionalCreationResult = class _BidirectionalCreationResult {
  static __wrap(ptr) {
    const obj = Object.create(_BidirectionalCreationResult.prototype);
    obj.__wbg_ptr = ptr;
    BidirectionalCreationResultFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    BidirectionalCreationResultFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_bidirectionalcreationresult_free(ptr, 0);
  }
  /**
   * The fully established HPKE channel.
   * @returns {EstablishedHpkeChannel}
   */
  get channel() {
    const ret = wasm.__wbg_get_bidirectionalcreationresult_channel(this.__wbg_ptr);
    return EstablishedHpkeChannel.__wrap(ret);
  }
  /**
   * The initial response.
   * @returns {string}
   */
  get initialResponse() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_bidirectionalcreationresult_initialResponse(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The fully established HPKE channel.
   * @param {EstablishedHpkeChannel} arg0
   */
  set channel(arg0) {
    _assertClass(arg0, EstablishedHpkeChannel);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_bidirectionalcreationresult_channel(this.__wbg_ptr, ptr0);
  }
  /**
   * The initial response.
   * @param {string} arg0
   */
  set initialResponse(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_bidirectionalcreationresult_initialResponse(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) BidirectionalCreationResult.prototype[Symbol.dispose] = BidirectionalCreationResult.prototype.free;
var CancelInfo = class _CancelInfo {
  static __wrap(ptr) {
    const obj = Object.create(_CancelInfo.prototype);
    obj.__wbg_ptr = ptr;
    CancelInfoFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    CancelInfoFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_cancelinfo_free(ptr, 0);
  }
  /**
   * Get the `code` (e.g. `m.user`) that was used to cancel the
   * verification.
   * @returns {string}
   */
  cancelCode() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.cancelinfo_cancelCode(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Was the verification cancelled by us?
   * @returns {boolean}
   */
  cancelledbyUs() {
    const ret = wasm.cancelinfo_cancelledbyUs(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get the human readable reason of the cancellation.
   * @returns {string}
   */
  reason() {
    const ret = wasm.cancelinfo_reason(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) CancelInfo.prototype[Symbol.dispose] = CancelInfo.prototype.free;
var CheckCode = class _CheckCode {
  static __wrap(ptr) {
    const obj = Object.create(_CheckCode.prototype);
    obj.__wbg_ptr = ptr;
    CheckCodeFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    CheckCodeFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_checkcode_free(ptr, 0);
  }
  /**
   * Convert the check code to an array of two bytes.
   *
   * The bytes can be converted to a more user-friendly representation.
   * {@link to_digit} and {@link toDigitNoLeadingZero} convert the bytes to a
   * two-digit number.
   * @returns {Uint8Array}
   */
  as_bytes() {
    const ret = wasm.checkcode_as_bytes(this.__wbg_ptr);
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
  /**
   * Convert the check code to two base-10 numbers, with no leading zero.
   *
   * This corresponds to the way the digits are defined in
   * {@link https://github.com/matrix-org/matrix-spec-proposals/pull/4388 MSC4388}.
   * @returns {number}
   */
  toDigitNoLeadingZero() {
    const ret = wasm.checkcode_toDigitNoLeadingZero(this.__wbg_ptr);
    return ret;
  }
  /**
   * Convert the check code to two base-10 numbers, allowing a leading zero.
   *
   * This corresponds to the way the digits were used in the initial version
   * of {@link https://github.com/matrix-org/matrix-spec-proposals/pull/4108 MSC4108}.
   * See {@link toDigitNoLeadingZero} for a more recent implementation.
   *
   * The number should be displayed with a leading 0 in case the first digit
   * is a 0.
   * @returns {number}
   */
  to_digit() {
    const ret = wasm.checkcode_to_digit(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) CheckCode.prototype[Symbol.dispose] = CheckCode.prototype.free;
var CollectStrategy = class _CollectStrategy {
  static __wrap(ptr) {
    const obj = Object.create(_CollectStrategy.prototype);
    obj.__wbg_ptr = ptr;
    CollectStrategyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    CollectStrategyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_collectstrategy_free(ptr, 0);
  }
  /**
   * Share with all (unblacklisted) devices.
   * @returns {CollectStrategy}
   */
  static allDevices() {
    const ret = wasm.collectstrategy_allDevices();
    return _CollectStrategy.__wrap(ret);
  }
  /**
   * Device based sharing strategy.
   *
   * @deprecated: use one of {@link allDevices}, {@link
   * errorOnUnverifiedUserProblem} or {@link onlyTrustedDevices}.
   * @param {boolean} only_allow_trusted_devices
   * @param {boolean} error_on_verified_user_problem
   * @returns {CollectStrategy}
   */
  static deviceBasedStrategy(only_allow_trusted_devices, error_on_verified_user_problem) {
    const ret = wasm.collectstrategy_deviceBasedStrategy(only_allow_trusted_devices, error_on_verified_user_problem);
    return _CollectStrategy.__wrap(ret);
  }
  /**
   * Tests for equality between two [`CollectStrategy`]s.
   * @param {CollectStrategy} other
   * @returns {boolean}
   */
  eq(other) {
    _assertClass(other, _CollectStrategy);
    const ret = wasm.collectstrategy_eq(this.__wbg_ptr, other.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Share with all devices, except that errors for *verified* users cause
   * sharing to fail with an error.
   *
   * In this strategy, if a verified user has an unsigned device, or
   * a verified user has replaced their identity, key
   * sharing will fail with an error.
   *
   * Otherwise, keys are shared with unsigned devices as normal.
   *
   * Once the problematic devices are blacklisted or whitelisted the
   * caller can try sharing a second time.
   * @returns {CollectStrategy}
   */
  static errorOnUnverifiedUserProblem() {
    const ret = wasm.collectstrategy_errorOnUnverifiedUserProblem();
    return _CollectStrategy.__wrap(ret);
  }
  /**
   * Share based on identity. Only distribute to devices signed by their
   * owner. If a user has no published identity he will not receive
   * any room keys.
   * @returns {CollectStrategy}
   */
  static identityBasedStrategy() {
    const ret = wasm.collectstrategy_identityBasedStrategy();
    return _CollectStrategy.__wrap(ret);
  }
  /**
   * Only share keys with devices that we "trust". A device is trusted if any
   * of the following is true:
   *     - It was manually marked as trusted.
   *     - It was marked as verified via interactive verification.
   *     - It is signed by its owner identity, and this identity has been
   *       trusted via interactive verification.
   *     - It is the current own device of the user.
   * @returns {CollectStrategy}
   */
  static onlyTrustedDevices() {
    const ret = wasm.collectstrategy_onlyTrustedDevices();
    return _CollectStrategy.__wrap(ret);
  }
};
if (Symbol.dispose) CollectStrategy.prototype[Symbol.dispose] = CollectStrategy.prototype.free;
var CrossSigningBootstrapRequests = class _CrossSigningBootstrapRequests {
  static __wrap(ptr) {
    const obj = Object.create(_CrossSigningBootstrapRequests.prototype);
    obj.__wbg_ptr = ptr;
    CrossSigningBootstrapRequestsFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    CrossSigningBootstrapRequestsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_crosssigningbootstraprequests_free(ptr, 0);
  }
  /**
   * An optional request to upload a device key.
   *
   * This will either be `undefined`, or an "outgoing request" as returned by
   * {@link OlmMachine.outgoingRequests}.
   *
   * If it is defined, the request should be sent first, and the result sent
   * back with {@link OlmMachine.markRequestAsSent}.
   * @returns {any}
   */
  get uploadKeysRequest() {
    const ret = wasm.__wbg_get_crosssigningbootstraprequests_uploadKeysRequest(this.__wbg_ptr);
    return ret;
  }
  /**
   * Request to upload key signatures, including those for the cross-signing
   * keys, and maybe some for the optional uploaded key too.
   *
   * Should be sent last.
   * @returns {SignatureUploadRequest}
   */
  get uploadSignaturesRequest() {
    const ret = wasm.__wbg_get_crosssigningbootstraprequests_uploadSignaturesRequest(this.__wbg_ptr);
    return SignatureUploadRequest.__wrap(ret);
  }
  /**
   * Request to upload the cross-signing keys.
   *
   * Should be sent second.
   * @returns {UploadSigningKeysRequest}
   */
  get uploadSigningKeysRequest() {
    const ret = wasm.__wbg_get_crosssigningbootstraprequests_uploadSigningKeysRequest(this.__wbg_ptr);
    return UploadSigningKeysRequest.__wrap(ret);
  }
};
if (Symbol.dispose) CrossSigningBootstrapRequests.prototype[Symbol.dispose] = CrossSigningBootstrapRequests.prototype.free;
var CrossSigningKeyExport = class _CrossSigningKeyExport {
  static __wrap(ptr) {
    const obj = Object.create(_CrossSigningKeyExport.prototype);
    obj.__wbg_ptr = ptr;
    CrossSigningKeyExportFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    CrossSigningKeyExportFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_crosssigningkeyexport_free(ptr, 0);
  }
  /**
   * The seed of the master key encoded as unpadded base64.
   * @returns {string | undefined}
   */
  get masterKey() {
    const ret = wasm.crosssigningkeyexport_masterKey(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The seed of the self signing key encoded as unpadded base64.
   * @returns {string | undefined}
   */
  get self_signing_key() {
    const ret = wasm.crosssigningkeyexport_self_signing_key(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The seed of the user signing key encoded as unpadded base64.
   * @returns {string | undefined}
   */
  get userSigningKey() {
    const ret = wasm.crosssigningkeyexport_userSigningKey(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
};
if (Symbol.dispose) CrossSigningKeyExport.prototype[Symbol.dispose] = CrossSigningKeyExport.prototype.free;
var CrossSigningStatus = class _CrossSigningStatus {
  static __wrap(ptr) {
    const obj = Object.create(_CrossSigningStatus.prototype);
    obj.__wbg_ptr = ptr;
    CrossSigningStatusFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    CrossSigningStatusFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_crosssigningstatus_free(ptr, 0);
  }
  /**
   * Do we have the master key?
   * @returns {boolean}
   */
  get hasMaster() {
    const ret = wasm.crosssigningstatus_hasMaster(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Do we have the self signing key? This one is necessary to sign
   * our own devices.
   * @returns {boolean}
   */
  get hasSelfSigning() {
    const ret = wasm.crosssigningstatus_hasSelfSigning(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Do we have the user signing key? This one is necessary to sign
   * other users.
   * @returns {boolean}
   */
  get hasUserSigning() {
    const ret = wasm.crosssigningstatus_hasUserSigning(this.__wbg_ptr);
    return ret !== 0;
  }
};
if (Symbol.dispose) CrossSigningStatus.prototype[Symbol.dispose] = CrossSigningStatus.prototype.free;
var Curve25519PublicKey = class _Curve25519PublicKey {
  static __wrap(ptr) {
    const obj = Object.create(_Curve25519PublicKey.prototype);
    obj.__wbg_ptr = ptr;
    Curve25519PublicKeyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    Curve25519PublicKeyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_curve25519publickey_free(ptr, 0);
  }
  /**
   * The number of bytes a Curve25519 public key has.
   * @returns {number}
   */
  get length() {
    const ret = wasm.curve25519publickey_length(this.__wbg_ptr);
    return ret >>> 0;
  }
  /**
   * Create a new [`Curve25519PublicKey`] from a base64 encoded string.
   * @param {string} key
   */
  constructor(key) {
    const ptr0 = passStringToWasm0(key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.curve25519publickey_new(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    Curve25519PublicKeyFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Serialize an Curve25519 public key to an unpadded base64
   * representation.
   * @returns {string}
   */
  toBase64() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.curve25519publickey_toBase64(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) Curve25519PublicKey.prototype[Symbol.dispose] = Curve25519PublicKey.prototype.free;
var Curve25519SecretKey = class _Curve25519SecretKey {
  static __wrap(ptr) {
    const obj = Object.create(_Curve25519SecretKey.prototype);
    obj.__wbg_ptr = ptr;
    Curve25519SecretKeyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    Curve25519SecretKeyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_curve25519secretkey_free(ptr, 0);
  }
  /**
   * Creates a `Curve25519SecretKey` from a base64-encoded representation of
   * the key.
   * @param {string} string
   * @returns {Curve25519SecretKey}
   */
  static fromBase64(string) {
    const ptr0 = passStringToWasm0(string, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.curve25519secretkey_fromBase64(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _Curve25519SecretKey.__wrap(ret[0]);
  }
  /**
   * Creates a `Curve25519SecretKey` from a raw byte slice.
   * @param {Uint8Array | number[]} slice
   * @returns {Curve25519SecretKey}
   */
  static fromUint8Array(slice) {
    const ptr0 = passArray8ToWasm0(slice, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.curve25519secretkey_fromUint8Array(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _Curve25519SecretKey.__wrap(ret[0]);
  }
  /**
   * Generates a new random Curve25519 secret key.
   * @returns {Curve25519SecretKey}
   */
  static new() {
    const ret = wasm.curve25519secretkey_new();
    return _Curve25519SecretKey.__wrap(ret);
  }
  /**
   * Encodes the secret key into a base64 string.
   * @returns {string}
   */
  toBase64() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.curve25519secretkey_toBase64(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Converts the secret key into a raw byte vector.
   * @returns {Uint8Array}
   */
  toUint8Array() {
    const ret = wasm.curve25519secretkey_toUint8Array(this.__wbg_ptr);
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
};
if (Symbol.dispose) Curve25519SecretKey.prototype[Symbol.dispose] = Curve25519SecretKey.prototype.free;
var DecryptedRoomEvent = class _DecryptedRoomEvent {
  static __wrap(ptr) {
    const obj = Object.create(_DecryptedRoomEvent.prototype);
    obj.__wbg_ptr = ptr;
    DecryptedRoomEventFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DecryptedRoomEventFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_decryptedroomevent_free(ptr, 0);
  }
  /**
   * If the keys for this message were shared-on-invite as part of an
   * [MSC4268] key bundle, the ID of the device from which this bundle
   * was sent.
   *
   * [MSC4268]: https://github.com/matrix-org/matrix-spec-proposals/pull/4268
   * @returns {DeviceId | undefined}
   */
  get forwarderDevice() {
    const ret = wasm.decryptedroomevent_forwarderDevice(this.__wbg_ptr);
    return ret === 0 ? void 0 : DeviceId.__wrap(ret);
  }
  /**
   * If the keys for this message were shared-on-invite as part of an
   * [MSC4268] key bundle, the ID of the user who sent us the bundle.
   *
   * [MSC4268]: https://github.com/matrix-org/matrix-spec-proposals/pull/4268
   * @returns {UserId | undefined}
   */
  get forwarder() {
    const ret = wasm.decryptedroomevent_forwarder(this.__wbg_ptr);
    return ret === 0 ? void 0 : UserId.__wrap(ret);
  }
  /**
   * Returns an empty array
   *
   * Previously, this returned the chain of Curve25519 keys through which
   * this session was forwarded, via `m.forwarded_room_key` events.
   * However, that is not cryptographically reliable, and clients should not
   * be using it.
   *
   * @see https://github.com/matrix-org/matrix-spec/issues/1089
   * @returns {string[]}
   */
  get forwardingCurve25519KeyChain() {
    const ret = wasm.decryptedroomevent_forwardingCurve25519KeyChain(this.__wbg_ptr);
    return ret;
  }
  /**
   * The signing Ed25519 key that have created the megolm key that
   * was used to decrypt this session.
   * @returns {string | undefined}
   */
  get senderClaimedEd25519Key() {
    const ret = wasm.decryptedroomevent_senderClaimedEd25519Key(this.__wbg_ptr);
    return ret;
  }
  /**
   * The Curve25519 key of the device that created the megolm
   * decryption key originally.
   * @returns {string}
   */
  get senderCurve25519Key() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.decryptedroomevent_senderCurve25519Key(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The device ID of the device that sent us the event, note this
   * is untrusted data unless `verification_state` is as well
   * trusted.
   * @returns {DeviceId | undefined}
   */
  get senderDevice() {
    const ret = wasm.decryptedroomevent_senderDevice(this.__wbg_ptr);
    return ret === 0 ? void 0 : DeviceId.__wrap(ret);
  }
  /**
   * The user ID of the event sender, note this is untrusted data
   * unless the `verification_state` is as well trusted.
   * @returns {UserId}
   */
  get sender() {
    const ret = wasm.decryptedroomevent_sender(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * The verification state of the device that sent us the event.
   * Note this is the state of the device at the time of
   * decryption. It may change in the future if a device gets
   * verified or deleted.
   * @param {boolean} strict
   * @returns {ShieldState}
   */
  shieldState(strict) {
    const ret = wasm.decryptedroomevent_shieldState(this.__wbg_ptr, strict);
    return ShieldState.__wrap(ret);
  }
  /**
   * The JSON-encoded decrypted event.
   * @returns {string}
   */
  get event() {
    const ret = wasm.__wbg_get_decryptedroomevent_event(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) DecryptedRoomEvent.prototype[Symbol.dispose] = DecryptedRoomEvent.prototype.free;
var DecryptedToDeviceEvent = class _DecryptedToDeviceEvent {
  static __wrap(ptr) {
    const obj = Object.create(_DecryptedToDeviceEvent.prototype);
    obj.__wbg_ptr = ptr;
    DecryptedToDeviceEventFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DecryptedToDeviceEventFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_decryptedtodeviceevent_free(ptr, 0);
  }
  /**
   * The type of processed to-device event. Always {@link
   * ProcessedToDeviceEventType.Decrypted} for this type.
   * @returns {ProcessedToDeviceEventType}
   */
  get type() {
    const ret = wasm.decryptedtodeviceevent_type(this.__wbg_ptr);
    return ret;
  }
  /**
   * The encryption information for the event.
   * @returns {ToDeviceEncryptionInfo}
   */
  get encryptionInfo() {
    const ret = wasm.__wbg_get_decryptedtodeviceevent_encryptionInfo(this.__wbg_ptr);
    return ToDeviceEncryptionInfo.__wrap(ret);
  }
  /**
   * The decrypted event, as if it had been sent in the clear, encoded as
   * JSON.
   *
   * Typically contains properties `type`, `sender` and `content`.
   *
   * (For room keys or secrets, some part of the content might have been
   * zeroized).
   * @returns {string}
   */
  get rawEvent() {
    const ret = wasm.__wbg_get_decryptedtodeviceevent_rawEvent(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) DecryptedToDeviceEvent.prototype[Symbol.dispose] = DecryptedToDeviceEvent.prototype.free;
var DecryptionErrorCode = Object.freeze({
  /**
   * The room key is not known
   */
  MissingRoomKey: 0,
  "0": "MissingRoomKey",
  /**
   * The room key is known but ratcheted
   */
  UnknownMessageIndex: 1,
  "1": "UnknownMessageIndex",
  /**
   * Decryption failed because of a mismatch between the identity keys of the
   * device we received the room key from and the identity keys recorded in
   * the plaintext of the room key to-device message.
   */
  MismatchedIdentityKeys: 2,
  "2": "MismatchedIdentityKeys",
  /**
   * We weren't able to link the message back to any known device.
   */
  UnknownSenderDevice: 3,
  "3": "UnknownSenderDevice",
  /**
   * The sender device is not cross-signed.
   */
  UnsignedSenderDevice: 4,
  "4": "UnsignedSenderDevice",
  /**
   * The sender's identity is unverified, but was previously verified.
   */
  SenderIdentityVerificationViolation: 5,
  "5": "SenderIdentityVerificationViolation",
  /**
   * Other failure.
   */
  UnableToDecrypt: 6,
  "6": "UnableToDecrypt",
  /**
   * The `sender` field on the event does not match the owner of the device
   * that established the Megolm session.
   */
  MismatchedSender: 7,
  "7": "MismatchedSender"
});
var DecryptionSettings = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DecryptionSettingsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_decryptionsettings_free(ptr, 0);
  }
  /**
   * Create a new `DecryptionSettings` with the given trust requirement.
   * @param {TrustRequirement} sender_device_trust_requirement
   */
  constructor(sender_device_trust_requirement) {
    const ret = wasm.decryptionsettings_new(sender_device_trust_requirement);
    this.__wbg_ptr = ret;
    DecryptionSettingsFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * The trust level required to decrypt the event
   * @returns {TrustRequirement}
   */
  get sender_device_trust_requirement() {
    const ret = wasm.__wbg_get_decryptionsettings_sender_device_trust_requirement(this.__wbg_ptr);
    return ret;
  }
  /**
   * The trust level required to decrypt the event
   * @param {TrustRequirement} arg0
   */
  set sender_device_trust_requirement(arg0) {
    wasm.__wbg_set_decryptionsettings_sender_device_trust_requirement(this.__wbg_ptr, arg0);
  }
};
if (Symbol.dispose) DecryptionSettings.prototype[Symbol.dispose] = DecryptionSettings.prototype.free;
var DehydratedDevice = class _DehydratedDevice {
  static __wrap(ptr) {
    const obj = Object.create(_DehydratedDevice.prototype);
    obj.__wbg_ptr = ptr;
    DehydratedDeviceFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DehydratedDeviceFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_dehydrateddevice_free(ptr, 0);
  }
  /**
   * Create the request to upload the dehydrated device
   * @param {string} initial_device_display_name
   * @param {DehydratedDeviceKey} dehydrated_device_key
   * @returns {Promise<PutDehydratedDeviceRequest>}
   */
  keysForUpload(initial_device_display_name, dehydrated_device_key) {
    _assertClass(dehydrated_device_key, DehydratedDeviceKey);
    const ret = wasm.dehydrateddevice_keysForUpload(this.__wbg_ptr, initial_device_display_name, dehydrated_device_key.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) DehydratedDevice.prototype[Symbol.dispose] = DehydratedDevice.prototype.free;
var DehydratedDeviceKey = class _DehydratedDeviceKey {
  static __wrap(ptr) {
    const obj = Object.create(_DehydratedDeviceKey.prototype);
    obj.__wbg_ptr = ptr;
    DehydratedDeviceKeyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DehydratedDeviceKeyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_dehydrateddevicekey_free(ptr, 0);
  }
  /**
   * Generates a dehydrated device key from a given array.
   * @param {Uint8Array} array
   * @returns {DehydratedDeviceKey}
   */
  static createKeyFromArray(array) {
    const ret = wasm.dehydrateddevicekey_createKeyFromArray(array);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _DehydratedDeviceKey.__wrap(ret[0]);
  }
  /**
   * Generates a new random dehydrated device key.
   * @returns {DehydratedDeviceKey}
   */
  static createRandomKey() {
    const ret = wasm.dehydrateddevicekey_createRandomKey();
    return _DehydratedDeviceKey.__wrap(ret);
  }
  /**
   * Convert the dehydrated device key to a base64-encoded string.
   * @returns {string}
   */
  toBase64() {
    const ret = wasm.dehydrateddevicekey_toBase64(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) DehydratedDeviceKey.prototype[Symbol.dispose] = DehydratedDeviceKey.prototype.free;
var DehydratedDevices = class _DehydratedDevices {
  static __wrap(ptr) {
    const obj = Object.create(_DehydratedDevices.prototype);
    obj.__wbg_ptr = ptr;
    DehydratedDevicesFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DehydratedDevicesFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_dehydrateddevices_free(ptr, 0);
  }
  /**
   * Create a new {@link DehydratedDevice} which can be uploaded to the
   * server.
   * @returns {Promise<DehydratedDevice>}
   */
  create() {
    const ret = wasm.dehydrateddevices_create(this.__wbg_ptr);
    return ret;
  }
  /**
   * Clear the dehydrated device key saved in the crypto store.
   * @returns {Promise<void>}
   */
  deleteDehydratedDeviceKey() {
    const ret = wasm.dehydrateddevices_deleteDehydratedDeviceKey(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the cached dehydrated device key if any.
   *
   * `None` if the key was not previously cached (via
   * {@link DehydratedDevices.saveDehydratedDeviceKey}).
   * @returns {Promise<DehydratedDeviceKey | undefined>}
   */
  getDehydratedDeviceKey() {
    const ret = wasm.dehydrateddevices_getDehydratedDeviceKey(this.__wbg_ptr);
    return ret;
  }
  /**
   * Rehydrate a dehydrated device.
   * @param {DehydratedDeviceKey} dehydrated_device_key
   * @param {DeviceId} device_id
   * @param {string} device_data
   * @returns {Promise<RehydratedDevice>}
   */
  rehydrate(dehydrated_device_key, device_id, device_data) {
    _assertClass(dehydrated_device_key, DehydratedDeviceKey);
    _assertClass(device_id, DeviceId);
    const ptr0 = passStringToWasm0(device_data, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.dehydrateddevices_rehydrate(this.__wbg_ptr, dehydrated_device_key.__wbg_ptr, device_id.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * Store the dehydrated device key in the crypto store.
   * @param {DehydratedDeviceKey} dehydrated_device_key
   * @returns {Promise<void>}
   */
  saveDehydratedDeviceKey(dehydrated_device_key) {
    _assertClass(dehydrated_device_key, DehydratedDeviceKey);
    const ret = wasm.dehydrateddevices_saveDehydratedDeviceKey(this.__wbg_ptr, dehydrated_device_key.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) DehydratedDevices.prototype[Symbol.dispose] = DehydratedDevices.prototype.free;
var Device = class _Device {
  static __wrap(ptr) {
    const obj = Object.create(_Device.prototype);
    obj.__wbg_ptr = ptr;
    DeviceFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DeviceFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_device_free(ptr, 0);
  }
  /**
   * Get the list of algorithms this device supports.
   *
   * Returns `Array<EncryptionAlgorithm>`.
   * @returns {EncryptionAlgorithm[]}
   */
  get algorithms() {
    const ret = wasm.device_algorithms(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the Curve25519 key of the given device.
   * @returns {Curve25519PublicKey | undefined}
   */
  get curve25519Key() {
    const ret = wasm.device_curve25519Key(this.__wbg_ptr);
    return ret === 0 ? void 0 : Curve25519PublicKey.__wrap(ret);
  }
  /**
   * The unique ID of the device.
   * @returns {DeviceId}
   */
  get deviceId() {
    const ret = wasm.device_deviceId(this.__wbg_ptr);
    return DeviceId.__wrap(ret);
  }
  /**
   * Get the human readable name of the device.
   * @returns {string | undefined}
   */
  get displayName() {
    const ret = wasm.device_displayName(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Get the Ed25519 key of the given device.
   * @returns {Ed25519PublicKey | undefined}
   */
  get ed25519Key() {
    const ret = wasm.device_ed25519Key(this.__wbg_ptr);
    return ret === 0 ? void 0 : Ed25519PublicKey.__wrap(ret);
  }
  /**
   * Encrypt a to-device message to be sent to this device, using Olm
   * encryption.
   *
   * Prior to calling this method you must ensure that an Olm session is
   * available for the target device. This can be done by calling
   * {@link OlmMachine.getMissingSessions}.
   *
   * The caller is responsible for sending the encrypted
   * event to the target device. If multiple messages are
   * encrypted for the same device using this method they should be sent in
   * the same order as they are encrypted.
   *
   * # Returns
   *
   * Returns a promise for a JSON string containing the `content` of an
   * encrypted event, which be used to create the payload for a
   * `/sendToDevice` API.
   * @param {string} event_type
   * @param {any} content
   * @param {CollectStrategy | null} [share_strategy]
   * @returns {Promise<string>}
   */
  encryptToDeviceEvent(event_type, content, share_strategy) {
    let ptr0, len0, ptr1 = 0;
    try {
      ptr0 = passStringToWasm0(event_type, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      if (!isLikeNone(share_strategy)) {
        _assertClass(share_strategy, CollectStrategy);
        ptr1 = share_strategy.__destroy_into_raw();
      }
    } catch (e) {
      if (ptr1) wasm.__wbg_collectstrategy_free(ptr1, 1);
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.device_encryptToDeviceEvent(this.__wbg_ptr, ptr0, len0, content, ptr1);
    return ret;
  }
  /**
   * Timestamp representing the first time this device has been seen (in
   * milliseconds).
   * @returns {bigint}
   */
  firstTimeSeen() {
    const ret = wasm.device_firstTimeSeen(this.__wbg_ptr);
    return BigInt.asUintN(64, ret);
  }
  /**
   * Get the key of the given key algorithm belonging to this device.
   * @param {DeviceKeyAlgorithmName} algorithm
   * @returns {DeviceKey | undefined}
   */
  getKey(algorithm) {
    const ret = wasm.device_getKey(this.__wbg_ptr, algorithm);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return ret[0] === 0 ? void 0 : DeviceKey.__wrap(ret[0]);
  }
  /**
   * Is the device locally marked as blacklisted?
   *
   * Blacklisted devices won’t receive any group sessions.
   * @returns {boolean}
   */
  isBlacklisted() {
    const ret = wasm.device_isBlacklisted(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this device cross-signed by its owner?
   * @returns {boolean}
   */
  isCrossSignedByOwner() {
    const ret = wasm.device_isCrossSignedByOwner(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this device considered to be verified using cross signing.
   * @returns {boolean}
   */
  isCrossSigningTrusted() {
    const ret = wasm.device_isCrossSigningTrusted(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Whether or not the device is a dehydrated device.
   * @returns {boolean}
   */
  get isDehydrated() {
    const ret = wasm.device_isDehydrated(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is the device deleted?
   * @returns {boolean}
   */
  isDeleted() {
    const ret = wasm.device_isDeleted(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is the device locally marked as trusted?
   * @returns {boolean}
   */
  isLocallyTrusted() {
    const ret = wasm.device_isLocallyTrusted(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this device considered to be verified.
   *
   * This method returns true if either the `is_locally_trusted`
   * method returns `true` or if the `is_cross_signing_trusted`
   * method returns `true`.
   * @returns {boolean}
   */
  isVerified() {
    const ret = wasm.device_isVerified(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get a map containing all the device keys.
   * @returns {Map<DeviceKeyId, DeviceKey>}
   */
  get keys() {
    const ret = wasm.device_keys(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the trust state of the device.
   * @returns {LocalTrust}
   */
  get localTrustState() {
    const ret = wasm.device_localTrustState(this.__wbg_ptr);
    return ret;
  }
  /**
   * Request an interactive verification with this device.
   *
   * Returns a 2-element array `[VerificationRequest, ToDeviceRequest]`.
   * @param {VerificationMethod[]} [methods]
   * @returns {[VerificationRequest, ToDeviceRequest]}
   */
  requestVerification(methods) {
    let ptr0 = 0, len0 = 0;
    try {
      if (!isLikeNone(methods)) {
        len0 = methods.length;
        ptr0 = wasm.__wbindgen_malloc(len0 * 8, 8) >>> 0;
        const view0 = getDataViewMemory0();
        for (let j0 = 0; j0 < len0; j0++) {
          const e0 = methods[j0];
          const p0 = ptr0 + j0 * 8;
          view0.setFloat64(p0 + 0, e0, true);
        }
      }
    } catch (e) {
      if (ptr0) wasm.__wbindgen_free(ptr0, len0 * 8, 8);
      throw e;
    }
    const ret = wasm.device_requestVerification(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Set the local trust state of the device to the given state.
   *
   * This won’t affect any cross signing trust state, this only
   * sets a flag marking to have the given trust state.
   *
   * `trust_state` represents the new trust state that should be
   * set for the device.
   * @param {LocalTrust} local_state
   * @returns {Promise<null>}
   */
  setLocalTrust(local_state) {
    const ret = wasm.device_setLocalTrust(this.__wbg_ptr, local_state);
    return ret;
  }
  /**
   * Get a map containing all the device signatures.
   * @returns {Signatures}
   */
  get signatures() {
    const ret = wasm.device_signatures(this.__wbg_ptr);
    return Signatures.__wrap(ret);
  }
  /**
   * The user ID of the device owner.
   * @returns {UserId}
   */
  get userId() {
    const ret = wasm.device_userId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * Mark this device as verified.
   * Works only if the device is owned by the current user.
   *
   * Returns a signature upload request that needs to be sent out.
   * @returns {Promise<SignatureUploadRequest>}
   */
  verify() {
    const ret = wasm.device_verify(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) Device.prototype[Symbol.dispose] = Device.prototype.free;
var DeviceId = class _DeviceId {
  static __wrap(ptr) {
    const obj = Object.create(_DeviceId.prototype);
    obj.__wbg_ptr = ptr;
    DeviceIdFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DeviceIdFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_deviceid_free(ptr, 0);
  }
  /**
   * Create a new `DeviceId`.
   * @param {string} id
   */
  constructor(id) {
    const ptr0 = passStringToWasm0(id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.deviceid_new(ptr0, len0);
    this.__wbg_ptr = ret;
    DeviceIdFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Return the device ID as a string.
   * @returns {string}
   */
  toString() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.deviceid_toString(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) DeviceId.prototype[Symbol.dispose] = DeviceId.prototype.free;
var DeviceKey = class _DeviceKey {
  static __wrap(ptr) {
    const obj = Object.create(_DeviceKey.prototype);
    obj.__wbg_ptr = ptr;
    DeviceKeyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DeviceKeyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_devicekey_free(ptr, 0);
  }
  /**
   * Get the value associated to the `Curve25519` device key name.
   * @returns {Curve25519PublicKey | undefined}
   */
  get curve25519() {
    const ret = wasm.devicekey_curve25519(this.__wbg_ptr);
    return ret === 0 ? void 0 : Curve25519PublicKey.__wrap(ret);
  }
  /**
   * Get the value associated to the `Ed25519` device key name.
   * @returns {Ed25519PublicKey | undefined}
   */
  get ed25519() {
    const ret = wasm.devicekey_ed25519(this.__wbg_ptr);
    return ret === 0 ? void 0 : Ed25519PublicKey.__wrap(ret);
  }
  /**
   * Get the name of the device key.
   * @returns {DeviceKeyName}
   */
  get name() {
    const ret = wasm.devicekey_name(this.__wbg_ptr);
    return ret;
  }
  /**
   * Convert the `DeviceKey` into a base64 encoded string.
   * @returns {string}
   */
  toBase64() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.devicekey_toBase64(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Get the value associated to the `Unknown` device key name.
   * @returns {string | undefined}
   */
  get unknown() {
    const ret = wasm.devicekey_unknown(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
};
if (Symbol.dispose) DeviceKey.prototype[Symbol.dispose] = DeviceKey.prototype.free;
var DeviceKeyAlgorithm = class _DeviceKeyAlgorithm {
  static __wrap(ptr) {
    const obj = Object.create(_DeviceKeyAlgorithm.prototype);
    obj.__wbg_ptr = ptr;
    DeviceKeyAlgorithmFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DeviceKeyAlgorithmFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_devicekeyalgorithm_free(ptr, 0);
  }
  /**
   * Read the device key algorithm's name. If the name is
   * `Unknown`, one may be interested by the `to_string` method to
   * read the original name.
   * @returns {DeviceKeyAlgorithmName}
   */
  get name() {
    const ret = wasm.devicekeyalgorithm_name(this.__wbg_ptr);
    return ret;
  }
  /**
   * Return the device key algorithm as a string.
   * @returns {string}
   */
  toString() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.devicekeyalgorithm_toString(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) DeviceKeyAlgorithm.prototype[Symbol.dispose] = DeviceKeyAlgorithm.prototype.free;
var DeviceKeyAlgorithmName = Object.freeze({
  /**
   * The Ed25519 signature algorithm.
   */
  Ed25519: 0,
  "0": "Ed25519",
  /**
   * The Curve25519 ECDH algorithm.
   */
  Curve25519: 1,
  "1": "Curve25519",
  /**
   * An unknown device key algorithm.
   */
  Unknown: 3,
  "3": "Unknown"
});
var DeviceKeyId = class _DeviceKeyId {
  static __wrap(ptr) {
    const obj = Object.create(_DeviceKeyId.prototype);
    obj.__wbg_ptr = ptr;
    DeviceKeyIdFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DeviceKeyIdFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_devicekeyid_free(ptr, 0);
  }
  /**
   * Returns key algorithm of the device key ID.
   * @returns {DeviceKeyAlgorithm}
   */
  get algorithm() {
    const ret = wasm.devicekeyid_algorithm(this.__wbg_ptr);
    return DeviceKeyAlgorithm.__wrap(ret);
  }
  /**
   * Returns device ID of the device key ID.
   * @returns {DeviceId}
   */
  get deviceId() {
    const ret = wasm.devicekeyid_deviceId(this.__wbg_ptr);
    return DeviceId.__wrap(ret);
  }
  /**
   * Parse/validate and create a new `DeviceKeyId`.
   * @param {string} id
   */
  constructor(id) {
    const ptr0 = passStringToWasm0(id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.devicekeyid_new(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    DeviceKeyIdFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Return the device key ID as a string.
   * @returns {string}
   */
  toString() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.devicekeyid_toString(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) DeviceKeyId.prototype[Symbol.dispose] = DeviceKeyId.prototype.free;
var DeviceKeyName = Object.freeze({
  /**
   * The curve25519 device key.
   */
  Curve25519: 0,
  "0": "Curve25519",
  /**
   * The ed25519 device key.
   */
  Ed25519: 1,
  "1": "Ed25519",
  /**
   * An unknown device key.
   */
  Unknown: 2,
  "2": "Unknown"
});
var DeviceLists = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    DeviceListsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_devicelists_free(ptr, 0);
  }
  /**
   * List of users who have updated their device identity keys or
   * who now share an encrypted room with the client since the
   * previous sync
   * @returns {UserId[]}
   */
  get changed() {
    const ret = wasm.devicelists_changed(this.__wbg_ptr);
    var v1 = getArrayJsValueFromWasm0(ret[0], ret[1]);
    wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
    return v1;
  }
  /**
   * Returns true if there are no device list updates.
   * @returns {boolean}
   */
  isEmpty() {
    const ret = wasm.devicelists_isEmpty(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * List of users who no longer share encrypted rooms since the
   * previous sync response.
   * @returns {UserId[]}
   */
  get left() {
    const ret = wasm.devicelists_left(this.__wbg_ptr);
    var v1 = getArrayJsValueFromWasm0(ret[0], ret[1]);
    wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
    return v1;
  }
  /**
   * Create an empty `DeviceLists`.
   *
   * `changed` and `left` must be an array of `UserId`.
   *
   * Items inside `changed` and `left` will be invalidated by this method. Be
   * careful not to use the `UserId`s after this method has been called.
   * @param {UserId[] | null} [changed]
   * @param {UserId[] | null} [left]
   */
  constructor(changed, left) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = isLikeNone(changed) ? 0 : passArrayJsValueToWasm0(changed, wasm.__wbindgen_malloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = isLikeNone(left) ? 0 : passArrayJsValueToWasm0(left, wasm.__wbindgen_malloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__externref_drop_slice(ptr1, len1);
        wasm.__wbindgen_free(ptr1, len1 * 4, 4);
      }
      if (ptr0) {
        wasm.__externref_drop_slice(ptr0, len0);
        wasm.__wbindgen_free(ptr0, len0 * 4, 4);
      }
      throw e;
    }
    const ret = wasm.devicelists_new(ptr0, len0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    DeviceListsFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
};
if (Symbol.dispose) DeviceLists.prototype[Symbol.dispose] = DeviceLists.prototype.free;
var Ecies = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EciesFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_ecies_free(ptr, 0);
  }
  /**
   * Create a [`EstablishedEcies`] from an initial message encrypted by the
   * other side.
   * @param {string} initial_message
   * @returns {InboundCreationResult}
   */
  establish_inbound_channel(initial_message) {
    const ptr0 = passStringToWasm0(initial_message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.ecies_establish_inbound_channel(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return InboundCreationResult.__wrap(ret[0]);
  }
  /**
   * Create an [`EstablishedEcies`] session using the other side's Curve25519
   * public key and an initial plaintext.
   *
   * After the channel has been established, we can encrypt messages to send
   * to the other side. The other side uses the initial message to
   * establishes the same channel on its side.
   * @param {Curve25519PublicKey} public_key
   * @param {string} initial_message
   * @returns {OutboundCreationResult}
   */
  establish_outbound_channel(public_key, initial_message) {
    _assertClass(public_key, Curve25519PublicKey);
    const ptr0 = passStringToWasm0(initial_message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.ecies_establish_outbound_channel(this.__wbg_ptr, public_key.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return OutboundCreationResult.__wrap(ret[0]);
  }
  /**
   * Create a new, random, unestablished ECIES session.
   *
   * This method will use the
   * [`MATRIX_QR_CODE_LOGIN`](https://github.com/matrix-org/matrix-spec-proposals/pull/4108)
   * info for domain separation when creating the session.
   */
  constructor() {
    const ret = wasm.ecies_new();
    this.__wbg_ptr = ret;
    EciesFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get our [`Curve25519PublicKey`].
   *
   * This public key needs to be sent to the other side to be able to
   * establish an ECIES channel.
   * @returns {Curve25519PublicKey}
   */
  public_key() {
    const ret = wasm.ecies_public_key(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
};
if (Symbol.dispose) Ecies.prototype[Symbol.dispose] = Ecies.prototype.free;
var Ed25519PublicKey = class _Ed25519PublicKey {
  static __wrap(ptr) {
    const obj = Object.create(_Ed25519PublicKey.prototype);
    obj.__wbg_ptr = ptr;
    Ed25519PublicKeyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    Ed25519PublicKeyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_ed25519publickey_free(ptr, 0);
  }
  /**
   * The number of bytes an Ed25519 public key has.
   * @returns {number}
   */
  get length() {
    const ret = wasm.ed25519publickey_length(this.__wbg_ptr);
    return ret >>> 0;
  }
  /**
   * Serialize an Ed25519 public key to an unpadded base64
   * representation.
   * @returns {string}
   */
  toBase64() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.ed25519publickey_toBase64(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) Ed25519PublicKey.prototype[Symbol.dispose] = Ed25519PublicKey.prototype.free;
var Ed25519Signature = class _Ed25519Signature {
  static __wrap(ptr) {
    const obj = Object.create(_Ed25519Signature.prototype);
    obj.__wbg_ptr = ptr;
    Ed25519SignatureFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    Ed25519SignatureFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_ed25519signature_free(ptr, 0);
  }
  /**
   * Try to create an Ed25519 signature from an unpadded base64
   * representation.
   * @param {string} signature
   */
  constructor(signature) {
    const ptr0 = passStringToWasm0(signature, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.ed25519signature_new(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    Ed25519SignatureFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Serialize a Ed25519 signature to an unpadded base64
   * representation.
   * @returns {string}
   */
  toBase64() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.ed25519signature_toBase64(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) Ed25519Signature.prototype[Symbol.dispose] = Ed25519Signature.prototype.free;
var Emoji = class _Emoji {
  static __wrap(ptr) {
    const obj = Object.create(_Emoji.prototype);
    obj.__wbg_ptr = ptr;
    EmojiFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EmojiFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_emoji_free(ptr, 0);
  }
  /**
   * The description of the emoji, for example ‘Dog’.
   * @returns {string}
   */
  get description() {
    const ret = wasm.emoji_description(this.__wbg_ptr);
    return ret;
  }
  /**
   * The emoji symbol that represents a part of the short auth
   * string, for example: 🐶
   * @returns {string}
   */
  get symbol() {
    const ret = wasm.emoji_symbol(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) Emoji.prototype[Symbol.dispose] = Emoji.prototype.free;
var EncryptedAttachment = class _EncryptedAttachment {
  static __wrap(ptr) {
    const obj = Object.create(_EncryptedAttachment.prototype);
    obj.__wbg_ptr = ptr;
    EncryptedAttachmentFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EncryptedAttachmentFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_encryptedattachment_free(ptr, 0);
  }
  /**
   * The actual encrypted data.
   *
   * **Warning**: It returns a **copy** of the entire encrypted
   * data; be nice with your memory.
   * @returns {Uint8Array}
   */
  get encryptedData() {
    const ret = wasm.encryptedattachment_encryptedData(this.__wbg_ptr);
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
  /**
   * Check whether the media encryption info has been consumed by
   * `Attachment.decrypt` already.
   * @returns {boolean}
   */
  get hasMediaEncryptionInfoBeenConsumed() {
    const ret = wasm.encryptedattachment_hasMediaEncryptionInfoBeenConsumed(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Return the media encryption info as a JSON-encoded object. The
   * structure is fully valid.
   *
   * If the media encryption info have been consumed already, it
   * will return `null`.
   * @returns {string | undefined}
   */
  get mediaEncryptionInfo() {
    const ret = wasm.encryptedattachment_mediaEncryptionInfo(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Create a new encrypted attachment manually.
   *
   * It needs encrypted data, stored in an `Uint8Array`, and a
   * [media encryption
   * information](https://docs.rs/matrix-sdk-crypto/latest/matrix_sdk_crypto/struct.MediaEncryptionInfo.html),
   * as a JSON-encoded object.
   *
   * The media encryption information aren't stored as a string:
   * they are parsed, validated and fully deserialized.
   *
   * See [the specification to learn
   * more](https://spec.matrix.org/unstable/client-server-api/#extensions-to-mroommessage-msgtypes).
   * @param {Uint8Array | number[]} encrypted_data
   * @param {string} media_encryption_info
   */
  constructor(encrypted_data, media_encryption_info) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passArray8ToWasm0(encrypted_data, wasm.__wbindgen_malloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passStringToWasm0(media_encryption_info, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.encryptedattachment_new(ptr0, len0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    EncryptedAttachmentFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
};
if (Symbol.dispose) EncryptedAttachment.prototype[Symbol.dispose] = EncryptedAttachment.prototype.free;
var EncryptionAlgorithm = Object.freeze({
  /**
   * Olm version 1 using Curve25519, AES-256, and SHA-256.
   */
  OlmV1Curve25519AesSha2: 0,
  "0": "OlmV1Curve25519AesSha2",
  /**
   * Megolm version 1 using AES-256 and SHA-256.
   */
  MegolmV1AesSha2: 1,
  "1": "MegolmV1AesSha2",
  /**
   * Unsupported algorithm.
   *
   * Applications should ignore this value if it is received, and should
   * never set it.
   */
  Unknown: 2,
  "2": "Unknown"
});
var EncryptionInfo = class _EncryptionInfo {
  static __wrap(ptr) {
    const obj = Object.create(_EncryptionInfo.prototype);
    obj.__wbg_ptr = ptr;
    EncryptionInfoFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EncryptionInfoFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_encryptioninfo_free(ptr, 0);
  }
  /**
   * The verification state of the device that sent us the event.
   * Note this is the state of the device at the time of
   * decryption. It may change in the future if a device gets
   * verified or deleted.
   *
   * # Arguments
   *
   * * `strict` - whether to enable "strict mode" verification. In non-strict
   *   mode, unverified users are given no shield, and keys that have been
   *   forwarded or restored from an insecure backup are given a grey shield
   *   (both get a red shield in strict mode).
   * @param {boolean} strict
   * @returns {ShieldState}
   */
  shieldState(strict) {
    const ret = wasm.encryptioninfo_shieldState(this.__wbg_ptr, strict);
    return ShieldState.__wrap(ret);
  }
  /**
   * The device ID of the user who sent us the keys with which we decrypted
   * this event as part of an MSC4268 key bundle, if present. Only applicable
   * for room events.
   * @returns {DeviceId | undefined}
   */
  get forwarderDevice() {
    const ret = wasm.__wbg_get_encryptioninfo_forwarderDevice(this.__wbg_ptr);
    return ret === 0 ? void 0 : DeviceId.__wrap(ret);
  }
  /**
   * The ID of the user who sent us the keys with which we decrypted this
   * event as part of an MSC4268 key bundle, if present. Only applicable for
   * room events.
   * @returns {UserId | undefined}
   */
  get forwarder() {
    const ret = wasm.__wbg_get_encryptioninfo_forwarder(this.__wbg_ptr);
    return ret === 0 ? void 0 : UserId.__wrap(ret);
  }
  /**
   * The signing Ed25519 key that created the megolm key that
   * was used to decrypt this session.
   * @returns {string | undefined}
   */
  get senderClaimedEd25519Key() {
    const ret = wasm.__wbg_get_encryptioninfo_senderClaimedEd25519Key(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * The base64-encoded public Curve25519 key of the device that created the
   * megolm decryption key originally.
   * @returns {string}
   */
  get senderCurve25519Key() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_encryptioninfo_senderCurve25519Key(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The device ID of the device that sent us the event.
   *
   * Note this is untrusted data unless {@link shieldState} shows that the
   * sender is verified.
   * @returns {DeviceId | undefined}
   */
  get senderDevice() {
    const ret = wasm.__wbg_get_encryptioninfo_senderDevice(this.__wbg_ptr);
    return ret === 0 ? void 0 : DeviceId.__wrap(ret);
  }
  /**
   * The user ID of the sender of the event.
   *
   * Note this is untrusted data unless {@link shieldState} shows that the
   * sender is verified.
   * @returns {UserId}
   */
  get sender() {
    const ret = wasm.__wbg_get_encryptioninfo_sender(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * The device ID of the user who sent us the keys with which we decrypted
   * this event as part of an MSC4268 key bundle, if present. Only applicable
   * for room events.
   * @param {DeviceId | null} [arg0]
   */
  set forwarderDevice(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, DeviceId);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_encryptioninfo_forwarderDevice(this.__wbg_ptr, ptr0);
  }
  /**
   * The ID of the user who sent us the keys with which we decrypted this
   * event as part of an MSC4268 key bundle, if present. Only applicable for
   * room events.
   * @param {UserId | null} [arg0]
   */
  set forwarder(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, UserId);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_encryptioninfo_forwarder(this.__wbg_ptr, ptr0);
  }
  /**
   * The signing Ed25519 key that created the megolm key that
   * was used to decrypt this session.
   * @param {string | null} [arg0]
   */
  set senderClaimedEd25519Key(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_encryptioninfo_senderClaimedEd25519Key(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The base64-encoded public Curve25519 key of the device that created the
   * megolm decryption key originally.
   * @param {string} arg0
   */
  set senderCurve25519Key(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_encryptioninfo_senderCurve25519Key(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The device ID of the device that sent us the event.
   *
   * Note this is untrusted data unless {@link shieldState} shows that the
   * sender is verified.
   * @param {DeviceId | null} [arg0]
   */
  set senderDevice(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, DeviceId);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_encryptioninfo_senderDevice(this.__wbg_ptr, ptr0);
  }
  /**
   * The user ID of the sender of the event.
   *
   * Note this is untrusted data unless {@link shieldState} shows that the
   * sender is verified.
   * @param {UserId} arg0
   */
  set sender(arg0) {
    _assertClass(arg0, UserId);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_encryptioninfo_sender(this.__wbg_ptr, ptr0);
  }
};
if (Symbol.dispose) EncryptionInfo.prototype[Symbol.dispose] = EncryptionInfo.prototype.free;
var EncryptionSettings = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EncryptionSettingsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_encryptionsettings_free(ptr, 0);
  }
  /**
   * Create a new `EncryptionSettings` with default values.
   */
  constructor() {
    const ret = wasm.encryptionsettings_new();
    this.__wbg_ptr = ret;
    EncryptionSettingsFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * The encryption algorithm that should be used in the room.
   * @returns {EncryptionAlgorithm}
   */
  get algorithm() {
    const ret = wasm.__wbg_get_encryptionsettings_algorithm(this.__wbg_ptr);
    return ret;
  }
  /**
   * Whether state event encryption is enabled.
   * @returns {boolean}
   */
  get encryptStateEvents() {
    const ret = wasm.__wbg_get_encryptionsettings_encryptStateEvents(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * The history visibility of the room when the session was
   * created.
   * @returns {HistoryVisibility}
   */
  get historyVisibility() {
    const ret = wasm.__wbg_get_encryptionsettings_historyVisibility(this.__wbg_ptr);
    return ret;
  }
  /**
   * How many messages should be sent before changing the session.
   * @returns {bigint}
   */
  get rotationPeriodMessages() {
    const ret = wasm.__wbg_get_encryptionsettings_rotationPeriodMessages(this.__wbg_ptr);
    return BigInt.asUintN(64, ret);
  }
  /**
   * How long the session should be used before changing it,
   * expressed in microseconds.
   * @returns {bigint}
   */
  get rotationPeriod() {
    const ret = wasm.__wbg_get_encryptionsettings_rotationPeriod(this.__wbg_ptr);
    return BigInt.asUintN(64, ret);
  }
  /**
   * Should untrusted devices receive the room key, or should they be
   * excluded from the conversation.
   * @returns {CollectStrategy}
   */
  get sharingStrategy() {
    const ret = wasm.__wbg_get_encryptionsettings_sharingStrategy(this.__wbg_ptr);
    return CollectStrategy.__wrap(ret);
  }
  /**
   * The encryption algorithm that should be used in the room.
   * @param {EncryptionAlgorithm} arg0
   */
  set algorithm(arg0) {
    wasm.__wbg_set_encryptionsettings_algorithm(this.__wbg_ptr, arg0);
  }
  /**
   * Whether state event encryption is enabled.
   * @param {boolean} arg0
   */
  set encryptStateEvents(arg0) {
    wasm.__wbg_set_encryptionsettings_encryptStateEvents(this.__wbg_ptr, arg0);
  }
  /**
   * The history visibility of the room when the session was
   * created.
   * @param {HistoryVisibility} arg0
   */
  set historyVisibility(arg0) {
    wasm.__wbg_set_encryptionsettings_historyVisibility(this.__wbg_ptr, arg0);
  }
  /**
   * How many messages should be sent before changing the session.
   * @param {bigint} arg0
   */
  set rotationPeriodMessages(arg0) {
    wasm.__wbg_set_encryptionsettings_rotationPeriodMessages(this.__wbg_ptr, arg0);
  }
  /**
   * How long the session should be used before changing it,
   * expressed in microseconds.
   * @param {bigint} arg0
   */
  set rotationPeriod(arg0) {
    wasm.__wbg_set_encryptionsettings_rotationPeriod(this.__wbg_ptr, arg0);
  }
  /**
   * Should untrusted devices receive the room key, or should they be
   * excluded from the conversation.
   * @param {CollectStrategy} arg0
   */
  set sharingStrategy(arg0) {
    _assertClass(arg0, CollectStrategy);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_encryptionsettings_sharingStrategy(this.__wbg_ptr, ptr0);
  }
};
if (Symbol.dispose) EncryptionSettings.prototype[Symbol.dispose] = EncryptionSettings.prototype.free;
var EstablishedEcies = class _EstablishedEcies {
  static __wrap(ptr) {
    const obj = Object.create(_EstablishedEcies.prototype);
    obj.__wbg_ptr = ptr;
    EstablishedEciesFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EstablishedEciesFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_establishedecies_free(ptr, 0);
  }
  /**
   * Get the [`CheckCode`] which uniquely identifies this
   * [`EstablishedEcies`] session.
   *
   * This check code can be used to verify and confirm that both sides of the
   * session are indeed using the same shared secret.
   * @returns {CheckCode}
   */
  check_code() {
    const ret = wasm.establishedecies_check_code(this.__wbg_ptr);
    return CheckCode.__wrap(ret);
  }
  /**
   * Decrypt the given message using this [`EstablishedEcies`] session.
   * @param {string} message
   * @returns {string}
   */
  decrypt(message) {
    let deferred3_0;
    let deferred3_1;
    try {
      const ptr0 = passStringToWasm0(message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      const len0 = WASM_VECTOR_LEN;
      const ret = wasm.establishedecies_decrypt(this.__wbg_ptr, ptr0, len0);
      var ptr2 = ret[0];
      var len2 = ret[1];
      if (ret[3]) {
        ptr2 = 0;
        len2 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred3_0 = ptr2;
      deferred3_1 = len2;
      return getStringFromWasm0(ptr2, len2);
    } finally {
      wasm.__wbindgen_free(deferred3_0, deferred3_1, 1);
    }
  }
  /**
   * Encrypt the given plaintext using this [`EstablishedEcies`] session.
   * @param {string} message
   * @returns {string}
   */
  encrypt(message) {
    let deferred2_0;
    let deferred2_1;
    try {
      const ptr0 = passStringToWasm0(message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      const len0 = WASM_VECTOR_LEN;
      const ret = wasm.establishedecies_encrypt(this.__wbg_ptr, ptr0, len0);
      deferred2_0 = ret[0];
      deferred2_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
    }
  }
  /**
   * Get our [`Curve25519PublicKey`].
   *
   * This public key needs to be sent to the other side so that it can
   * complete the ECIES channel establishment.
   * @returns {Curve25519PublicKey}
   */
  public_key() {
    const ret = wasm.establishedecies_public_key(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
};
if (Symbol.dispose) EstablishedEcies.prototype[Symbol.dispose] = EstablishedEcies.prototype.free;
var EstablishedHpkeChannel = class _EstablishedHpkeChannel {
  static __wrap(ptr) {
    const obj = Object.create(_EstablishedHpkeChannel.prototype);
    obj.__wbg_ptr = ptr;
    EstablishedHpkeChannelFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EstablishedHpkeChannelFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_establishedhpkechannel_free(ptr, 0);
  }
  /**
   * Get the `CheckCode` which uniquely identifies this { @link
   * EstablishedHpkeChannel }.
   *
   * This check code can be used to verify and confirm that both sides of the
   * session are indeed using the same shared secret.
   * @returns {HpkeCheckCode}
   */
  get checkCode() {
    const ret = wasm.establishedhpkechannel_checkCode(this.__wbg_ptr);
    return HpkeCheckCode.__wrap(ret);
  }
  /**
   * Decrypt the given message using this HPKE channel.
   * @param {string} message
   * @param {Uint8Array | number[]} aad
   * @returns {string}
   */
  open(message, aad) {
    let deferred4_0;
    let deferred4_1;
    try {
      let ptr0, len0, ptr1, len1;
      try {
        ptr0 = passStringToWasm0(message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len0 = WASM_VECTOR_LEN;
        ptr1 = passArray8ToWasm0(aad, wasm.__wbindgen_malloc);
        len1 = WASM_VECTOR_LEN;
      } catch (e) {
        if (ptr1) {
          wasm.__wbindgen_free(ptr1, len1 * 1, 1);
        }
        if (ptr0) {
          wasm.__wbindgen_free(ptr0, len0 * 1, 1);
        }
        throw e;
      }
      const ret = wasm.establishedhpkechannel_open(this.__wbg_ptr, ptr0, len0, ptr1, len1);
      var ptr3 = ret[0];
      var len3 = ret[1];
      if (ret[3]) {
        ptr3 = 0;
        len3 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred4_0 = ptr3;
      deferred4_1 = len3;
      return getStringFromWasm0(ptr3, len3);
    } finally {
      wasm.__wbindgen_free(deferred4_0, deferred4_1, 1);
    }
  }
  /**
   * Get our `Curve25519PublicKey`.
   *
   * This public key needs to be sent to the other side so that it can
   * complete the HPKE channel establishment.
   * @returns {Curve25519PublicKey}
   */
  get publicKey() {
    const ret = wasm.establishedhpkechannel_publicKey(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
  /**
   * Encrypt the given plaintext using this HPKE channel.
   * @param {string} message
   * @param {Uint8Array | number[]} aad
   * @returns {string}
   */
  seal(message, aad) {
    let deferred3_0;
    let deferred3_1;
    try {
      let ptr0, len0, ptr1, len1;
      try {
        ptr0 = passStringToWasm0(message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len0 = WASM_VECTOR_LEN;
        ptr1 = passArray8ToWasm0(aad, wasm.__wbindgen_malloc);
        len1 = WASM_VECTOR_LEN;
      } catch (e) {
        if (ptr1) {
          wasm.__wbindgen_free(ptr1, len1 * 1, 1);
        }
        if (ptr0) {
          wasm.__wbindgen_free(ptr0, len0 * 1, 1);
        }
        throw e;
      }
      const ret = wasm.establishedhpkechannel_seal(this.__wbg_ptr, ptr0, len0, ptr1, len1);
      deferred3_0 = ret[0];
      deferred3_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred3_0, deferred3_1, 1);
    }
  }
};
if (Symbol.dispose) EstablishedHpkeChannel.prototype[Symbol.dispose] = EstablishedHpkeChannel.prototype.free;
var EventId = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    EventIdFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_eventid_free(ptr, 0);
  }
  /**
   * Returns the event's localpart.
   * @returns {string}
   */
  get localpart() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.eventid_localpart(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Parse/validate and create a new `EventId`.
   * @param {string} id
   */
  constructor(id) {
    const ptr0 = passStringToWasm0(id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.eventid_new(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    EventIdFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Returns the server name of the event ID.
   * @returns {ServerName | undefined}
   */
  get serverName() {
    const ret = wasm.eventid_serverName(this.__wbg_ptr);
    return ret === 0 ? void 0 : ServerName.__wrap(ret);
  }
  /**
   * Return the event ID as a string.
   * @returns {string}
   */
  toString() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.eventid_toString(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) EventId.prototype[Symbol.dispose] = EventId.prototype.free;
var HistoryVisibility = Object.freeze({
  /**
   * Previous events are accessible to newly joined members from
   * the point they were invited onwards.
   *
   * Events stop being accessible when the member's state changes
   * to something other than *invite* or *join*.
   */
  Invited: 0,
  "0": "Invited",
  /**
   * Previous events are accessible to newly joined members from
   * the point they joined the room onwards.
   *
   * Events stop being accessible when the member's state changes
   * to something other than *join*.
   */
  Joined: 1,
  "1": "Joined",
  /**
   * Previous events are always accessible to newly joined members.
   *
   * All events in the room are accessible, even those sent when
   * the member was not a part of the room.
   */
  Shared: 2,
  "2": "Shared",
  /**
   * All events while this is the `HistoryVisibility` value may be
   * shared by any participating homeserver with anyone, regardless
   * of whether they have ever joined the room.
   */
  WorldReadable: 3,
  "3": "WorldReadable"
});
var HpkeCheckCode = class _HpkeCheckCode {
  static __wrap(ptr) {
    const obj = Object.create(_HpkeCheckCode.prototype);
    obj.__wbg_ptr = ptr;
    HpkeCheckCodeFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    HpkeCheckCodeFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_hpkecheckcode_free(ptr, 0);
  }
  /**
   * Convert the check code to an array of two bytes.
   *
   * The bytes can be converted to a more user-friendly representation. The
   * {@ link CheckCode.to_digit} converts the bytes to a two-digit number.
   * @returns {Uint8Array}
   */
  as_bytes() {
    const ret = wasm.hpkecheckcode_as_bytes(this.__wbg_ptr);
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
  /**
   * Convert the check code to two base-10 numbers.
   *
   * The number should be displayed with a leading 0 in case the first digit
   * is a 0.
   * @returns {number}
   */
  to_digit() {
    const ret = wasm.hpkecheckcode_to_digit(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) HpkeCheckCode.prototype[Symbol.dispose] = HpkeCheckCode.prototype.free;
var HpkeRecipientChannel = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    HpkeRecipientChannelFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_hpkerecipientchannel_free(ptr, 0);
  }
  /**
   * Create a { @link UnidirectionalRecipientChannel } from an initial
   * message encrypted by the other side.
   * @param {string} initial_message
   * @param {Uint8Array | number[]} aad
   * @returns {HpkeRecipientCreationResult}
   */
  establishChannel(initial_message, aad) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passStringToWasm0(initial_message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passArray8ToWasm0(aad, wasm.__wbindgen_malloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.hpkerecipientchannel_establishChannel(this.__wbg_ptr, ptr0, len0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return HpkeRecipientCreationResult.__wrap(ret[0]);
  }
  /**
   * Create a new, random, unestablished HPKE session.
   *
   * This method will use the
   * [`MATRIX_QR_CODE_LOGIN`](https://github.com/matrix-org/matrix-spec-proposals/pull/4108)
   * info for domain separation when creating the session.
   */
  constructor() {
    const ret = wasm.hpkerecipientchannel_new();
    this.__wbg_ptr = ret;
    HpkeRecipientChannelFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get our { @link Curve25519PublicKey }.
   *
   * This public key needs to be sent to the other side to be able to
   * establish an HPKE channel.
   * @returns {Curve25519PublicKey}
   */
  get publicKey() {
    const ret = wasm.hpkerecipientchannel_publicKey(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
};
if (Symbol.dispose) HpkeRecipientChannel.prototype[Symbol.dispose] = HpkeRecipientChannel.prototype.free;
var HpkeRecipientCreationResult = class _HpkeRecipientCreationResult {
  static __wrap(ptr) {
    const obj = Object.create(_HpkeRecipientCreationResult.prototype);
    obj.__wbg_ptr = ptr;
    HpkeRecipientCreationResultFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    HpkeRecipientCreationResultFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_hpkerecipientcreationresult_free(ptr, 0);
  }
  /**
   * The established HPKE channel.
   * @returns {UnidirectionalRecipientChannel}
   */
  get channel() {
    const ret = wasm.__wbg_get_hpkerecipientcreationresult_channel(this.__wbg_ptr);
    return UnidirectionalRecipientChannel.__wrap(ret);
  }
  /**
   * The plaintext of the initial message.
   * @returns {string}
   */
  get message() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_hpkerecipientcreationresult_message(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The established HPKE channel.
   * @param {UnidirectionalRecipientChannel} arg0
   */
  set channel(arg0) {
    _assertClass(arg0, UnidirectionalRecipientChannel);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_hpkerecipientcreationresult_channel(this.__wbg_ptr, ptr0);
  }
  /**
   * The plaintext of the initial message.
   * @param {string} arg0
   */
  set message(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_hpkerecipientcreationresult_message(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) HpkeRecipientCreationResult.prototype[Symbol.dispose] = HpkeRecipientCreationResult.prototype.free;
var HpkeSenderChannel = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    HpkeSenderChannelFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_hpkesenderchannel_free(ptr, 0);
  }
  /**
   * Create a { @link UnidirectionalRecipientChannel } from an initial
   * message encrypted by the other side.
   * @param {Curve25519PublicKey} their_public_key
   * @param {string} initial_message
   * @param {Uint8Array | number[]} aad
   * @returns {HpkeSenderCreationResult}
   */
  establishChannel(their_public_key, initial_message, aad) {
    let ptr0, ptr1, len1, ptr2, len2;
    try {
      _assertClass(their_public_key, Curve25519PublicKey);
      ptr0 = their_public_key.__destroy_into_raw();
      ptr1 = passStringToWasm0(initial_message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      ptr2 = passArray8ToWasm0(aad, wasm.__wbindgen_malloc);
      len2 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr2) {
        wasm.__wbindgen_free(ptr2, len2 * 1, 1);
      }
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) wasm.__wbg_curve25519publickey_free(ptr0, 1);
      throw e;
    }
    const ret = wasm.hpkesenderchannel_establishChannel(this.__wbg_ptr, ptr0, ptr1, len1, ptr2, len2);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return HpkeSenderCreationResult.__wrap(ret[0]);
  }
  /**
   * Create a new, random, unestablished HPKE session.
   *
   * This method will use the
   * [`MATRIX_QR_CODE_LOGIN`](https://github.com/matrix-org/matrix-spec-proposals/pull/4108)
   * info for domain separation when creating the session.
   */
  constructor() {
    const ret = wasm.hpkesenderchannel_new();
    this.__wbg_ptr = ret;
    HpkeSenderChannelFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
};
if (Symbol.dispose) HpkeSenderChannel.prototype[Symbol.dispose] = HpkeSenderChannel.prototype.free;
var HpkeSenderCreationResult = class _HpkeSenderCreationResult {
  static __wrap(ptr) {
    const obj = Object.create(_HpkeSenderCreationResult.prototype);
    obj.__wbg_ptr = ptr;
    HpkeSenderCreationResultFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    HpkeSenderCreationResultFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_hpkesendercreationresult_free(ptr, 0);
  }
  /**
   * The established HPKE channel.
   * @returns {UnidirectionalSenderChannel}
   */
  get channel() {
    const ret = wasm.__wbg_get_hpkesendercreationresult_channel(this.__wbg_ptr);
    return UnidirectionalSenderChannel.__wrap(ret);
  }
  /**
   * The initial encrypted message.
   * @returns {string}
   */
  get message() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_hpkesendercreationresult_message(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The established HPKE channel.
   * @param {UnidirectionalSenderChannel} arg0
   */
  set channel(arg0) {
    _assertClass(arg0, UnidirectionalSenderChannel);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_hpkesendercreationresult_channel(this.__wbg_ptr, ptr0);
  }
  /**
   * The initial encrypted message.
   * @param {string} arg0
   */
  set message(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_hpkesendercreationresult_message(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) HpkeSenderCreationResult.prototype[Symbol.dispose] = HpkeSenderCreationResult.prototype.free;
var IdentityKeys = class _IdentityKeys {
  static __wrap(ptr) {
    const obj = Object.create(_IdentityKeys.prototype);
    obj.__wbg_ptr = ptr;
    IdentityKeysFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    IdentityKeysFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_identitykeys_free(ptr, 0);
  }
  /**
   * The Curve25519 public key, used for establish shared secrets.
   * @returns {Curve25519PublicKey}
   */
  get curve25519() {
    const ret = wasm.__wbg_get_identitykeys_curve25519(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
  /**
   * The Ed25519 public key, used for signing.
   * @returns {Ed25519PublicKey}
   */
  get ed25519() {
    const ret = wasm.__wbg_get_identitykeys_ed25519(this.__wbg_ptr);
    return Ed25519PublicKey.__wrap(ret);
  }
  /**
   * The Curve25519 public key, used for establish shared secrets.
   * @param {Curve25519PublicKey} arg0
   */
  set curve25519(arg0) {
    _assertClass(arg0, Curve25519PublicKey);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_identitykeys_curve25519(this.__wbg_ptr, ptr0);
  }
  /**
   * The Ed25519 public key, used for signing.
   * @param {Ed25519PublicKey} arg0
   */
  set ed25519(arg0) {
    _assertClass(arg0, Ed25519PublicKey);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_identitykeys_ed25519(this.__wbg_ptr, ptr0);
  }
};
if (Symbol.dispose) IdentityKeys.prototype[Symbol.dispose] = IdentityKeys.prototype.free;
var InboundCreationResult = class _InboundCreationResult {
  static __wrap(ptr) {
    const obj = Object.create(_InboundCreationResult.prototype);
    obj.__wbg_ptr = ptr;
    InboundCreationResultFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    InboundCreationResultFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_inboundcreationresult_free(ptr, 0);
  }
  /**
   * The established ECIES channel.
   * @returns {EstablishedEcies}
   */
  get channel() {
    const ret = wasm.__wbg_get_inboundcreationresult_channel(this.__wbg_ptr);
    return EstablishedEcies.__wrap(ret);
  }
  /**
   * The plaintext of the initial message.
   * @returns {string}
   */
  get message() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_inboundcreationresult_message(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The established ECIES channel.
   * @param {EstablishedEcies} arg0
   */
  set channel(arg0) {
    _assertClass(arg0, EstablishedEcies);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_inboundcreationresult_channel(this.__wbg_ptr, ptr0);
  }
  /**
   * The plaintext of the initial message.
   * @param {string} arg0
   */
  set message(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_inboundcreationresult_message(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) InboundCreationResult.prototype[Symbol.dispose] = InboundCreationResult.prototype.free;
var InboundGroupSession = class _InboundGroupSession {
  static __wrap(ptr) {
    const obj = Object.create(_InboundGroupSession.prototype);
    obj.__wbg_ptr = ptr;
    InboundGroupSessionFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    InboundGroupSessionFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_inboundgroupsession_free(ptr, 0);
  }
  /**
   * Has the session been imported from a file or server-side backup? As
   * opposed to being directly received as an `m.room_key` event.
   * @returns {boolean}
   */
  hasBeenImported() {
    const ret = wasm.inboundgroupsession_hasBeenImported(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * The room where this session is used in.
   * @returns {RoomId}
   */
  get roomId() {
    const ret = wasm.inboundgroupsession_roomId(this.__wbg_ptr);
    return RoomId.__wrap(ret);
  }
  /**
   * The Curve25519 key of the sender of this session, as a
   * [Curve25519PublicKey].
   * @returns {Curve25519PublicKey}
   */
  get senderKey() {
    const ret = wasm.inboundgroupsession_senderKey(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
  /**
   * Returns the unique identifier for this session.
   * @returns {string}
   */
  get sessionId() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.inboundgroupsession_sessionId(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) InboundGroupSession.prototype[Symbol.dispose] = InboundGroupSession.prototype.free;
var InvalidToDeviceEvent = class _InvalidToDeviceEvent {
  static __wrap(ptr) {
    const obj = Object.create(_InvalidToDeviceEvent.prototype);
    obj.__wbg_ptr = ptr;
    InvalidToDeviceEventFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    InvalidToDeviceEventFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_invalidtodeviceevent_free(ptr, 0);
  }
  /**
   * The original message as received from sync, encoded as JSON.
   * @returns {string}
   */
  get rawEvent() {
    const ret = wasm.__wbg_get_invalidtodeviceevent_rawEvent(this.__wbg_ptr);
    return ret;
  }
  /**
   * The type of processed to-device event. Always {@link
   * ProcessedToDeviceEventType.Invalid} for this type.
   * @returns {ProcessedToDeviceEventType}
   */
  get type() {
    const ret = wasm.invalidtodeviceevent_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) InvalidToDeviceEvent.prototype[Symbol.dispose] = InvalidToDeviceEvent.prototype.free;
var KeysBackupRequest = class _KeysBackupRequest {
  static __wrap(ptr) {
    const obj = Object.create(_KeysBackupRequest.prototype);
    obj.__wbg_ptr = ptr;
    KeysBackupRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    KeysBackupRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_keysbackuprequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the rest of the payload: `rooms`.
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_keysbackuprequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * The request ID.
   * @returns {string}
   */
  get id() {
    const ret = wasm.__wbg_get_keysbackuprequest_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * The backup version that these room keys should be part of.
   * @returns {string}
   */
  get version() {
    const ret = wasm.__wbg_get_keysbackuprequest_version(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `KeysBackupRequest`.
   * @param {string} id
   * @param {string} body
   * @param {string} version
   */
  constructor(id, body, version) {
    const ret = wasm.keysbackuprequest_new(id, body, version);
    this.__wbg_ptr = ret;
    KeysBackupRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get its request type.
   * @returns {RequestType}
   */
  get type() {
    const ret = wasm.keysbackuprequest_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) KeysBackupRequest.prototype[Symbol.dispose] = KeysBackupRequest.prototype.free;
var KeysClaimRequest = class _KeysClaimRequest {
  static __wrap(ptr) {
    const obj = Object.create(_KeysClaimRequest.prototype);
    obj.__wbg_ptr = ptr;
    KeysClaimRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    KeysClaimRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_keysclaimrequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the rest of the payload: `timeout`,
   * `one_time_keys`.
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_keysclaimrequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * The request ID.
   * @returns {string}
   */
  get id() {
    const ret = wasm.__wbg_get_keysclaimrequest_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `KeysClaimRequest`.
   * @param {string} id
   * @param {string} body
   */
  constructor(id, body) {
    const ret = wasm.keysclaimrequest_new(id, body);
    this.__wbg_ptr = ret;
    KeysClaimRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get its request type.
   * @returns {RequestType}
   */
  get type() {
    const ret = wasm.keysclaimrequest_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) KeysClaimRequest.prototype[Symbol.dispose] = KeysClaimRequest.prototype.free;
var KeysQueryRequest = class _KeysQueryRequest {
  static __wrap(ptr) {
    const obj = Object.create(_KeysQueryRequest.prototype);
    obj.__wbg_ptr = ptr;
    KeysQueryRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    KeysQueryRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_keysqueryrequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the rest of the payload: `timeout`,
   * `device_keys`, `token`.
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_keysqueryrequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * The request ID.
   * @returns {string}
   */
  get id() {
    const ret = wasm.__wbg_get_keysqueryrequest_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `KeysQueryRequest`.
   * @param {string} id
   * @param {string} body
   */
  constructor(id, body) {
    const ret = wasm.keysqueryrequest_new(id, body);
    this.__wbg_ptr = ret;
    KeysQueryRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get its request type.
   * @returns {RequestType}
   */
  get type() {
    const ret = wasm.keysqueryrequest_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) KeysQueryRequest.prototype[Symbol.dispose] = KeysQueryRequest.prototype.free;
var KeysUploadRequest = class _KeysUploadRequest {
  static __wrap(ptr) {
    const obj = Object.create(_KeysUploadRequest.prototype);
    obj.__wbg_ptr = ptr;
    KeysUploadRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    KeysUploadRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_keysuploadrequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the rest of the payload: `device_keys`,
   * `one_time_keys`, `fallback_keys`.
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_keysuploadrequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * The request ID.
   * @returns {string}
   */
  get id() {
    const ret = wasm.__wbg_get_keysuploadrequest_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `KeysUploadRequest`.
   * @param {string} id
   * @param {string} body
   */
  constructor(id, body) {
    const ret = wasm.keysuploadrequest_new(id, body);
    this.__wbg_ptr = ret;
    KeysUploadRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get its request type.
   * @returns {RequestType}
   */
  get type() {
    const ret = wasm.keysuploadrequest_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) KeysUploadRequest.prototype[Symbol.dispose] = KeysUploadRequest.prototype.free;
var LocalTrust = Object.freeze({
  /**
   * The device has been verified and is trusted.
   */
  Verified: 0,
  "0": "Verified",
  /**
   * The device been blacklisted from communicating.
   */
  BlackListed: 1,
  "1": "BlackListed",
  /**
   * The trust state of the device is being ignored.
   */
  Ignored: 2,
  "2": "Ignored",
  /**
   * The trust state is unset.
   */
  Unset: 3,
  "3": "Unset"
});
var LoggerLevel = Object.freeze({
  /**
   * `TRACE` level.
   *
   * Designate very low priority, often extremely verbose,
   * information.
   */
  Trace: 0,
  "0": "Trace",
  /**
   * `DEBUG` level.
   *
   * Designate lower priority information.
   */
  Debug: 1,
  "1": "Debug",
  /**
   * `INFO` level.
   *
   * Designate useful information.
   */
  Info: 2,
  "2": "Info",
  /**
   * `WARN` level.
   *
   * Designate hazardous situations.
   */
  Warn: 3,
  "3": "Warn",
  /**
   * `ERROR` level.
   *
   * Designate very serious errors.
   */
  Error: 4,
  "4": "Error"
});
var MaybeSignature = class _MaybeSignature {
  static __wrap(ptr) {
    const obj = Object.create(_MaybeSignature.prototype);
    obj.__wbg_ptr = ptr;
    MaybeSignatureFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    MaybeSignatureFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_maybesignature_free(ptr, 0);
  }
  /**
   * The base64 encoded string that is claimed to contain a
   * signature but could not be decoded, if any.
   * @returns {string | undefined}
   */
  get invalidSignatureSource() {
    const ret = wasm.maybesignature_invalidSignatureSource(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Check whether the signature could not be successfully decoded.
   * @returns {boolean}
   */
  isInvalid() {
    const ret = wasm.maybesignature_isInvalid(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Check whether the signature has been successfully decoded.
   * @returns {boolean}
   */
  isValid() {
    const ret = wasm.maybesignature_isValid(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * The signature, if successfully decoded.
   * @returns {Signature | undefined}
   */
  get signature() {
    const ret = wasm.maybesignature_signature(this.__wbg_ptr);
    return ret === 0 ? void 0 : Signature.__wrap(ret);
  }
};
if (Symbol.dispose) MaybeSignature.prototype[Symbol.dispose] = MaybeSignature.prototype.free;
var MegolmDecryptionError = class _MegolmDecryptionError {
  static __wrap(ptr) {
    const obj = Object.create(_MegolmDecryptionError.prototype);
    obj.__wbg_ptr = ptr;
    MegolmDecryptionErrorFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    MegolmDecryptionErrorFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_megolmdecryptionerror_free(ptr, 0);
  }
  /**
   * Description code for the error. See `DecryptionErrorCode`
   * @returns {DecryptionErrorCode}
   */
  get code() {
    const ret = wasm.__wbg_get_megolmdecryptionerror_code(this.__wbg_ptr);
    return ret;
  }
  /**
   * detailed description
   * @returns {string}
   */
  get description() {
    const ret = wasm.__wbg_get_megolmdecryptionerror_description(this.__wbg_ptr);
    return ret;
  }
  /**
   * Textual description of the withheld code, if any.
   *
   * Example: "The sender has disabled encrypting to unverified devices."
   *
   * `undefined` if we have not received a withheld code for the megolm
   * session.
   * @returns {string | undefined}
   */
  get maybe_withheld() {
    const ret = wasm.megolmdecryptionerror_maybe_withheld(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Creates generic error with description
   * @param {string} desc
   * @returns {MegolmDecryptionError}
   */
  static unable_to_decrypt(desc) {
    const ptr0 = passStringToWasm0(desc, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.megolmdecryptionerror_unable_to_decrypt(ptr0, len0);
    return _MegolmDecryptionError.__wrap(ret);
  }
  /**
   * The withheld code, if any.
   *
   * Example: "m.unverified"
   *
   * `undefined` if we have not received a withheld code for the megolm
   * session.
   * @returns {string | undefined}
   */
  get withheldCode() {
    const ret = wasm.megolmdecryptionerror_withheldCode(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
};
if (Symbol.dispose) MegolmDecryptionError.prototype[Symbol.dispose] = MegolmDecryptionError.prototype.free;
var MegolmV1BackupKey = class _MegolmV1BackupKey {
  static __wrap(ptr) {
    const obj = Object.create(_MegolmV1BackupKey.prototype);
    obj.__wbg_ptr = ptr;
    MegolmV1BackupKeyFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    MegolmV1BackupKeyFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_megolmv1backupkey_free(ptr, 0);
  }
  /**
   * Get the full name of the backup algorithm this backup key supports.
   * @returns {string}
   */
  get algorithm() {
    const ret = wasm.megolmv1backupkey_algorithm(this.__wbg_ptr);
    return ret;
  }
  /**
   * The actual base64 encoded public key.
   * @returns {string}
   */
  get publicKeyBase64() {
    const ret = wasm.megolmv1backupkey_publicKeyBase64(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) MegolmV1BackupKey.prototype[Symbol.dispose] = MegolmV1BackupKey.prototype.free;
var Migration = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    MigrationFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_migration_free(ptr, 0);
  }
  /**
   * Import the base dataset from a libolm-based setup to a vodozemac-based
   * setup stored in IndexedDB.
   *
   * Populates the user credentials, Olm account, backup data, etc. This is
   * the first step in the migration process. Once this base data is
   * imported, further data can be imported with {@link
   * migrateOlmSessions}, {@link migrateMegolmSessions}, and TODO room
   * settings.
   *
   * # Arguments
   *
   * * `data` - The data to be migrated
   * * `pickle_key` - The libolm pickle key that was used to pickle the olm
   *   account objects.
   * * `store_handle` - A connection to the CryptoStore which will be used to
   *   store the vodozemac data.
   * * `logger` - An optional logger instance to use for writing log messages
   *   during the migration operation. An instance of `JsLogger`.
   * @param {BaseMigrationData} data
   * @param {Uint8Array} pickle_key
   * @param {StoreHandle} store_handle
   * @param {JsLogger} [logger]
   * @returns {Promise<void>}
   */
  static migrateBaseData(data, pickle_key, store_handle, logger) {
    _assertClass(data, BaseMigrationData);
    _assertClass(store_handle, StoreHandle);
    const ret = wasm.migration_migrateBaseData(data.__wbg_ptr, pickle_key, store_handle.__wbg_ptr, isLikeNone(logger) ? 0 : addToExternrefTable0(logger));
    return ret;
  }
  /**
   * Migrate Megolm sessions of a libolm-based setup to a vodozemac-based
   * setup stored in an indexedDB crypto store.
   *
   * Before this method can be used, {@link migrateBaseData} must be used to
   * import the base data into the crypto store.
   *
   * This method should be called a number of times, with separate batches of
   * `sessions`. If a progress display is given, it can be updated after
   * each batch is successfully imported.
   *
   * # Arguments
   *
   * * `sessions` - An `Array` of {@link PickledInboundGroupSession}s to
   *   import. Items inside `sessions` will be invalidated by this method.
   * * `pickle_key` - The libolm pickle key that was used to pickle the
   *   megolm session objects.
   * * `store_handle` - A connection to the CryptoStore which will be used to
   *   store the vodozemac data.
   * * `logger` - An optional logger instance to use for writing log messages
   *   during the migration operation. An instance of `JsLogger`.
   * @param {PickledInboundGroupSession[]} sessions
   * @param {Uint8Array} pickle_key
   * @param {StoreHandle} store_handle
   * @param {JsLogger} [logger]
   * @returns {Promise<void>}
   */
  static migrateMegolmSessions(sessions, pickle_key, store_handle, logger) {
    _assertClass(store_handle, StoreHandle);
    const ptr0 = passArrayJsValueToWasm0(sessions, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.migration_migrateMegolmSessions(ptr0, len0, pickle_key, store_handle.__wbg_ptr, isLikeNone(logger) ? 0 : addToExternrefTable0(logger));
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Migrate Olm sessions of a libolm-based setup to a vodozemac-based setup
   * stored in an indexedDB crypto store.
   *
   * Before this method can be used, {@link migrateBaseData} must be used to
   * import the base data into the crypto store.
   *
   * This method should be called a number of times, with separate batches of
   * `sessions`. If a progress display is given, it can be updated after
   * each batch is successfully imported.
   *
   * # Arguments
   *
   * * `sessions` - An `Array` of {@link PickledSession}s to import. Items
   *   inside `sessions` will be invalidated by this method.
   * * `pickle_key` - The libolm pickle key that was used to pickle the olm
   *   session objects.
   * * `store_handle` - A connection to the CryptoStore which will be used to
   *   store the vodozemac data.
   * * `logger` - An optional logger instance to use for writing log messages
   *   during the migration operation. An instance of `JsLogger`.
   * @param {PickledSession[]} sessions
   * @param {Uint8Array} pickle_key
   * @param {StoreHandle} store_handle
   * @param {JsLogger} [logger]
   * @returns {Promise<void>}
   */
  static migrateOlmSessions(sessions, pickle_key, store_handle, logger) {
    _assertClass(store_handle, StoreHandle);
    const ptr0 = passArrayJsValueToWasm0(sessions, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.migration_migrateOlmSessions(ptr0, len0, pickle_key, store_handle.__wbg_ptr, isLikeNone(logger) ? 0 : addToExternrefTable0(logger));
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
};
if (Symbol.dispose) Migration.prototype[Symbol.dispose] = Migration.prototype.free;
var Msc4108IntentData = class _Msc4108IntentData {
  static __wrap(ptr) {
    const obj = Object.create(_Msc4108IntentData.prototype);
    obj.__wbg_ptr = ptr;
    Msc4108IntentDataFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    Msc4108IntentDataFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_msc4108intentdata_free(ptr, 0);
  }
  /**
   * Get the URL of the rendezvous server which will be used to exchange
   * messages between the two devices.
   * @returns {string}
   */
  get rendezvousUrl() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_msc4108intentdata_rendezvousUrl(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Get the server name of the homeserver which the new device will be
   * logged in to.
   *
   * This will be only available if the existing device has generated the QR
   * code and the new device is the one scanning the QR code.
   * @returns {string | undefined}
   */
  get serverName() {
    const ret = wasm.__wbg_get_msc4108intentdata_serverName(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Get the URL of the rendezvous server which will be used to exchange
   * messages between the two devices.
   * @param {string} arg0
   */
  set rendezvousUrl(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_msc4108intentdata_rendezvousUrl(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * Get the server name of the homeserver which the new device will be
   * logged in to.
   *
   * This will be only available if the existing device has generated the QR
   * code and the new device is the one scanning the QR code.
   * @param {string | null} [arg0]
   */
  set serverName(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_msc4108intentdata_serverName(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) Msc4108IntentData.prototype[Symbol.dispose] = Msc4108IntentData.prototype.free;
var Msc4388IntentData = class _Msc4388IntentData {
  static __wrap(ptr) {
    const obj = Object.create(_Msc4388IntentData.prototype);
    obj.__wbg_ptr = ptr;
    Msc4388IntentDataFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    Msc4388IntentDataFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_msc4388intentdata_free(ptr, 0);
  }
  /**
   * The base URL of the homeserver that the device generating the QR is
   * using.
   * @returns {string}
   */
  get baseUrl() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_msc4388intentdata_baseUrl(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The ID of the rendezvous session, can be used to exchange messages with
   * the other device.
   * @returns {string}
   */
  get rendezvousId() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_msc4388intentdata_rendezvousId(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The base URL of the homeserver that the device generating the QR is
   * using.
   * @param {string} arg0
   */
  set baseUrl(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_msc4388intentdata_baseUrl(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The ID of the rendezvous session, can be used to exchange messages with
   * the other device.
   * @param {string} arg0
   */
  set rendezvousId(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_msc4388intentdata_rendezvousId(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) Msc4388IntentData.prototype[Symbol.dispose] = Msc4388IntentData.prototype.free;
var OlmMachine = class _OlmMachine {
  static __wrap(ptr) {
    const obj = Object.create(_OlmMachine.prototype);
    obj.__wbg_ptr = ptr;
    OlmMachineFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    OlmMachineFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_olmmachine_free(ptr, 0);
  }
  /**
   * Encrypt a batch of room keys and return a request that needs to be sent
   * out to backup the room keys.
   *
   * Returns an optional {@link KeysBackupRequest}.
   * @returns {Promise<KeysBackupRequest | undefined>}
   */
  backupRoomKeys() {
    const ret = wasm.olmmachine_backupRoomKeys(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new cross signing identity and get the upload request
   * to push the new public keys to the server.
   *
   * Warning: This will delete any existing cross signing keys that
   * might exist on the server and thus will reset the trust
   * between all the devices.
   *
   * Uploading these keys will require user interactive auth.
   *
   * # Arguments
   *
   * * `reset`, whether the method should create a new identity or use the
   *   existing one during the request. If set to true, the request will
   *   attempt to upload a new identity. If set to false, the request will
   *   attempt to upload the existing identity. Since the uploading process
   *   requires user interactive authentication, which involves sending out
   *   the same request multiple times, setting this argument to false
   *   enables you to reuse the same request.
   *
   * Returns a {@link CrossSigningBootstrapRequests}.
   * @param {boolean} reset
   * @returns {Promise<CrossSigningBootstrapRequests>}
   */
  bootstrapCrossSigning(reset) {
    const ret = wasm.olmmachine_bootstrapCrossSigning(this.__wbg_ptr, reset);
    return ret;
  }
  /**
   * Assemble, and encrypt, a room key bundle for sharing encrypted history,
   * as per {@link https://github.com/matrix-org/matrix-spec-proposals/pull/4268|MSC4268}.
   *
   * Returns `undefined` if there are no keys to share in the given room,
   * otherwise an {@link EncryptedAttachment}.
   *
   * The data should be uploaded to the media server, and the details then
   * passed to {@link shareRoomKeyBundleData}.
   *
   * @experimental
   * @param {RoomId} room_id
   * @returns {Promise<EncryptedAttachment | undefined>}
   */
  buildRoomKeyBundle(room_id) {
    _assertClass(room_id, RoomId);
    const ret = wasm.olmmachine_buildRoomKeyBundle(this.__wbg_ptr, room_id.__wbg_ptr);
    return ret;
  }
  /**
   * Store the fact that we are no longer waiting for a key bundle in the
   * given room.
   *
   * The counterpart to {@link storeRoomPendingKeyBundle}. Should be called
   * when, for example, we leave a room, or have successfully imported a
   * bundle.
   *
   * @experimental
   * @param {RoomId} room_id
   * @returns {Promise<void>}
   */
  clearRoomPendingKeyBundle(room_id) {
    _assertClass(room_id, RoomId);
    const ret = wasm.olmmachine_clearRoomPendingKeyBundle(this.__wbg_ptr, room_id.__wbg_ptr);
    return ret;
  }
  /**
   * Shut down the `OlmMachine`.
   *
   * The `OlmMachine` cannot be used after this method has been called.
   *
   * All associated resources will be closed too, like IndexedDB
   * connections.
   */
  close() {
    const ptr = this.__destroy_into_raw();
    wasm.olmmachine_close(ptr);
  }
  /**
   * Get the status of the private cross signing keys.
   *
   * This can be used to check which private cross signing keys we
   * have stored locally.
   * @returns {Promise<CrossSigningStatus>}
   */
  crossSigningStatus() {
    const ret = wasm.olmmachine_crossSigningStatus(this.__wbg_ptr);
    return ret;
  }
  /**
   * Try to decrypt a reader into a list of exported room keys.
   *
   * `encrypted_exported_room_keys` is the result from
   * `encrypt_exported_room_keys`. `passphrase` is the passphrase that was
   * used when calling `encrypt_exported_room_keys`.
   * @param {string} encrypted_exported_room_keys
   * @param {string} passphrase
   * @returns {string}
   */
  static decryptExportedRoomKeys(encrypted_exported_room_keys, passphrase) {
    let deferred4_0;
    let deferred4_1;
    try {
      let ptr0, len0, ptr1, len1;
      try {
        ptr0 = passStringToWasm0(encrypted_exported_room_keys, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len0 = WASM_VECTOR_LEN;
        ptr1 = passStringToWasm0(passphrase, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len1 = WASM_VECTOR_LEN;
      } catch (e) {
        if (ptr1) {
          wasm.__wbindgen_free(ptr1, len1 * 1, 1);
        }
        if (ptr0) {
          wasm.__wbindgen_free(ptr0, len0 * 1, 1);
        }
        throw e;
      }
      const ret = wasm.olmmachine_decryptExportedRoomKeys(ptr0, len0, ptr1, len1);
      var ptr3 = ret[0];
      var len3 = ret[1];
      if (ret[3]) {
        ptr3 = 0;
        len3 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred4_0 = ptr3;
      deferred4_1 = len3;
      return getStringFromWasm0(ptr3, len3);
    } finally {
      wasm.__wbindgen_free(deferred4_0, deferred4_1, 1);
    }
  }
  /**
   * Decrypt an event from a room timeline.
   *
   * # Arguments
   *
   * * `event`, the event that should be decrypted.
   * * `room_id`, the ID of the room where the event was sent to.
   *
   * # Returns
   *
   * A `Promise` which resolves to a {@link DecryptedRoomEvent} instance, or
   * rejects with a {@link MegolmDecryptionError} instance.
   * @param {string} event
   * @param {RoomId} room_id
   * @param {DecryptionSettings} decryption_settings
   * @returns {Promise<DecryptedRoomEvent>}
   */
  decryptRoomEvent(event, room_id, decryption_settings) {
    _assertClass(room_id, RoomId);
    _assertClass(decryption_settings, DecryptionSettings);
    const ptr0 = passStringToWasm0(event, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_decryptRoomEvent(this.__wbg_ptr, ptr0, len0, room_id.__wbg_ptr, decryption_settings.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Manage dehydrated devices
   * @returns {DehydratedDevices}
   */
  dehydratedDevices() {
    const ret = wasm.olmmachine_dehydratedDevices(this.__wbg_ptr);
    return DehydratedDevices.__wrap(ret);
  }
  /**
   * Delete all secrets with the given secret name from the inbox.
   *
   * Should be called after handling the secrets with
   * `get_secrets_from_inbox`.
   *
   * # Arguments
   *
   * * `secret_name` - The name of the secret to delete.
   * @param {string} secret_name
   * @returns {Promise<void>}
   */
  deleteSecretsFromInbox(secret_name) {
    const ptr0 = passStringToWasm0(secret_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_deleteSecretsFromInbox(this.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * The time, in milliseconds since the unix epoch, at which the `Account`
   * backing this `OlmMachine` was created.
   *
   * An `Account` is created when an `OlmMachine` is first instantiated
   * against a given `Store`, at which point it creates identity keys etc.
   * This method returns the timestamp, according to the local clock, at
   * which that happened.
   * @returns {number}
   */
  get deviceCreationTimeMs() {
    const ret = wasm.olmmachine_deviceCreationTimeMs(this.__wbg_ptr);
    return ret;
  }
  /**
   * The unique device ID that identifies this `OlmMachine`.
   * @returns {DeviceId}
   */
  get deviceId() {
    const ret = wasm.olmmachine_deviceId(this.__wbg_ptr);
    return DeviceId.__wrap(ret);
  }
  /**
   * Disable and reset our backup state.
   *
   * This will remove any pending backup request, remove the backup key and
   * reset the backup state of each room key we have.
   *
   * Returns `Promise<void>`.
   * @returns {Promise<void>}
   */
  disableBackup() {
    const ret = wasm.olmmachine_disableBackup(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the display name of our own device.
   * @returns {Promise<string | undefined>}
   */
  get displayName() {
    const ret = wasm.olmmachine_displayName(this.__wbg_ptr);
    return ret;
  }
  /**
   * Activate the given backup key to be used with the given backup version.
   *
   * **Warning**: The caller needs to make sure that the given `BackupKey` is
   * trusted, otherwise we might be encrypting room keys that a malicious
   * party could decrypt.
   *
   * The {@link verifyBackup} method can be used to do so.
   *
   * Returns `Promise<void>`.
   * @param {string} public_key_base_64
   * @param {string} version
   * @returns {Promise<void>}
   */
  enableBackupV1(public_key_base_64, version) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passStringToWasm0(public_key_base_64, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passStringToWasm0(version, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_enableBackupV1(this.__wbg_ptr, ptr0, len0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Encrypt the list of exported room keys using the given passphrase.
   *
   * `exported_room_keys` is a list of sessions that should be encrypted
   * (it's generally returned by `export_room_keys`). `passphrase` is the
   * passphrase that will be used to encrypt the exported room keys. And
   * `rounds` is the number of rounds that should be used for the key
   * derivation when the passphrase gets turned into an AES key. More rounds
   * are increasingly computationnally intensive and as such help against
   * brute-force attacks. Should be at least `10_000`, while values in the
   * `100_000` ranges should be preferred.
   * @param {string} exported_room_keys
   * @param {string} passphrase
   * @param {number} rounds
   * @returns {string}
   */
  static encryptExportedRoomKeys(exported_room_keys, passphrase, rounds) {
    let deferred5_0;
    let deferred5_1;
    try {
      const val3 = +rounds;
      let ptr0, len0, ptr1, len1;
      try {
        ptr0 = passStringToWasm0(exported_room_keys, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len0 = WASM_VECTOR_LEN;
        ptr1 = passStringToWasm0(passphrase, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
        len1 = WASM_VECTOR_LEN;
      } catch (e) {
        if (ptr1) {
          wasm.__wbindgen_free(ptr1, len1 * 1, 1);
        }
        if (ptr0) {
          wasm.__wbindgen_free(ptr0, len0 * 1, 1);
        }
        throw e;
      }
      const ret = wasm.olmmachine_encryptExportedRoomKeys(ptr0, len0, ptr1, len1, val3);
      var ptr4 = ret[0];
      var len4 = ret[1];
      if (ret[3]) {
        ptr4 = 0;
        len4 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred5_0 = ptr4;
      deferred5_1 = len4;
      return getStringFromWasm0(ptr4, len4);
    } finally {
      wasm.__wbindgen_free(deferred5_0, deferred5_1, 1);
    }
  }
  /**
   * Encrypt a room message for the given room.
   *
   * **Note**: A room key needs to be shared with the group of users that are
   * members in the given room. If this is not done this method will panic.
   *
   * The usual flow to encrypt an event using this state machine is as
   * follows:
   *
   * 1. Get the one-time key claim request to establish 1:1 Olm sessions for
   *    the room members of the room we wish to participate in. This is done
   *    using the [`get_missing_sessions()`](Self::get_missing_sessions)
   *    method. This method call should be locked per call.
   *
   * 2. Share a room key with all the room members using the
   *    [`share_room_key()`](Self::share_room_key). This method call should
   *    be locked per room.
   *
   * 3. Encrypt the event using this method.
   *
   * 4. Send the encrypted event to the server.
   *
   * After the room key is shared steps 1 and 2 will become noops, unless
   * there's some changes in the room membership or in the list of devices a
   * member has.
   *
   *
   * `room_id` is the ID of the room for which the message should
   * be encrypted. `event_type` is the type of the event. `content`
   * is the plaintext content of the message that should be
   * encrypted.
   *
   * # Panics
   *
   * Panics if a group session for the given room wasn't shared
   * beforehand.
   * @param {RoomId} room_id
   * @param {string} event_type
   * @param {string} content
   * @returns {Promise<string>}
   */
  encryptRoomEvent(room_id, event_type, content) {
    _assertClass(room_id, RoomId);
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passStringToWasm0(event_type, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passStringToWasm0(content, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_encryptRoomEvent(this.__wbg_ptr, room_id.__wbg_ptr, ptr0, len0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Encrypt a state event for the given room.
   *
   * This method encrypts a state event for the specified room, using the
   * current group session. The event will be encrypted so that only
   * authorized room members can decrypt it.
   *
   * **Note**: A room key must have been shared with the group of users in
   * the room before calling this method. If not, this method will panic.
   *
   * The usual flow to encrypt a state event using this machine is identical
   * to that outlined for [`OlmMachine::encrypt_room_event`].
   *
   * # Arguments
   *
   * * `room_id` - The ID of the room for which the state event should be
   *   encrypted.
   * * `event_type` - The type of the state event.
   * * `state_key` - The state key for the event.
   * * `content` - The plaintext JSON content of the event to encrypt.
   *
   * # Returns
   *
   * A `Promise` resolving to a JSON string containing the encrypted event.
   *
   * # Panics
   *
   * Panics if a group session for the given room was not previously shared.
   * @param {RoomId} room_id
   * @param {string} event_type
   * @param {string} state_key
   * @param {string} content
   * @returns {Promise<string>}
   */
  encryptStateEvent(room_id, event_type, state_key, content) {
    _assertClass(room_id, RoomId);
    let ptr0, len0, ptr1, len1, ptr2, len2;
    try {
      ptr0 = passStringToWasm0(event_type, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passStringToWasm0(state_key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      ptr2 = passStringToWasm0(content, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len2 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr2) {
        wasm.__wbindgen_free(ptr2, len2 * 1, 1);
      }
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_encryptStateEvent(this.__wbg_ptr, room_id.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Export all the private cross signing keys we have.
   *
   * The export will contain the seeds for the ed25519 keys as
   * unpadded base64 encoded strings.
   *
   * Returns `undefined` if we don’t have any private cross signing keys;
   * otherwise returns a `CrossSigningKeyExport`.
   * @returns {Promise<CrossSigningKeyExport | undefined>}
   */
  exportCrossSigningKeys() {
    const ret = wasm.olmmachine_exportCrossSigningKeys(this.__wbg_ptr);
    return ret;
  }
  /**
   * Export the keys that match the given predicate.
   *
   * `predicate` is a closure that will be called for every known
   * `InboundGroupSession`, which represents a room key. If the closure
   * returns `true`, the `InboundGroupSession` will be included in the
   * export; otherwise it won't.
   *
   * Returns a Promise containing a Result containing a String which is a
   * JSON-encoded array of ExportedRoomKey objects.
   * @param {(session: InboundGroupSession) => boolean} predicate
   * @returns {Promise<string>}
   */
  exportRoomKeys(predicate) {
    const ret = wasm.olmmachine_exportRoomKeys(this.__wbg_ptr, predicate);
    return ret;
  }
  /**
   * Export all the secrets we have in the store into a {@link
   * SecretsBundle}.
   *
   * This method will export all the private cross-signing keys and, if
   * available, the private part of a backup key and its accompanying
   * version.
   *
   * The method will fail if we don't have all three private cross-signing
   * keys available.
   *
   * **Warning**: Only export this and share it with a trusted recipient,
   * i.e. if an existing device is sharing this with a new device.
   * @returns {Promise<SecretsBundle>}
   */
  exportSecretsBundle() {
    const ret = wasm.olmmachine_exportSecretsBundle(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get a list of all rooms where we are waiting for a key bundle.
   *
   * @see getPendingKeyBundleDetailsForRoom
   *
   * @experimental
   * @returns {Promise<Array<RoomPendingKeyBundleDetails>>}
   */
  getAllRoomsPendingKeyBundles() {
    const ret = wasm.olmmachine_getAllRoomsPendingKeyBundles(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the backup keys we have saved in our store.
   * Returns a `Promise` for {@link BackupKeys}.
   * @returns {Promise<BackupKeys>}
   */
  getBackupKeys() {
    const ret = wasm.olmmachine_getBackupKeys(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get a specific device of a user.
   *
   * ### Parameters
   *
   * * `user_id` - The unique ID of the user that the device belongs to.
   *
   * * `device_id` - The unique ID of the device.
   *
   * * `timeout_secs` - The amount of time we should wait for a `/keys/query`
   *   response before returning if the user's device list has been marked as
   *   stale. **Note**, this assumes that the requests from {@link
   *   OlmMachine.outgoingRequests} are being processed and sent out.
   *
   *   If unset, we will return immediately even if the device list is stale.
   *
   * ### Returns
   *
   * If the device is known, a {@link Device}. Otherwise, `undefined`.
   * @param {UserId} user_id
   * @param {DeviceId} device_id
   * @param {number | null} [timeout_secs]
   * @returns {Promise<Device | undefined>}
   */
  getDevice(user_id, device_id, timeout_secs) {
    _assertClass(user_id, UserId);
    _assertClass(device_id, DeviceId);
    const ret = wasm.olmmachine_getDevice(this.__wbg_ptr, user_id.__wbg_ptr, device_id.__wbg_ptr, !isLikeNone(timeout_secs), isLikeNone(timeout_secs) ? 0 : timeout_secs);
    return ret;
  }
  /**
   * Get the cross signing user identity of a user.
   *
   * Returns a promise for an {@link OwnUserIdentity}, a
   * {@link OtherUserIdentity}, or `undefined`.
   * @param {UserId} user_id
   * @returns {Promise<OwnUserIdentity | OtherUserIdentity | undefined>}
   */
  getIdentity(user_id) {
    _assertClass(user_id, UserId);
    const ret = wasm.olmmachine_getIdentity(this.__wbg_ptr, user_id.__wbg_ptr);
    return ret;
  }
  /**
   * Get the a key claiming request for the user/device pairs that
   * we are missing Olm sessions for.
   *
   * Returns `null` if no key claiming request needs to be sent
   * out, otherwise it returns a `KeysClaimRequest` object.
   *
   * Sessions need to be established between devices so group
   * sessions for a room can be shared with them.
   *
   * This should be called every time a group session needs to be
   * shared as well as between sync calls. After a sync some
   * devices may request room keys without us having a valid Olm
   * session with them, making it impossible to server the room key
   * request, thus it’s necessary to check for missing sessions
   * between sync as well.
   *
   * Note: Care should be taken that only one such request at a
   * time is in flight, e.g. using a lock.
   *
   * The response of a successful key claiming requests needs to be
   * passed to the `OlmMachine` with the `mark_request_as_sent`.
   *
   * `users` represents the list of users that we should check if
   * we lack a session with one of their devices. This can be an
   * empty iterator when calling this method between sync requests.
   *
   * Items inside `users` will be invalidated by this method. Be careful not
   * to use the `UserId`s after this method has been called.
   * @param {UserId[]} users
   * @returns {Promise<KeysClaimRequest | null>}
   */
  getMissingSessions(users) {
    const ptr0 = passArrayJsValueToWasm0(users, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_getMissingSessions(this.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * See if we have recently accepted an invitation to the given room.
   *
   * If we have accepted an invite to a room without finding an
   * {@link https://github.com/matrix-org/matrix-spec-proposals/pull/4268|MSC4268}
   * key bundle, we should accept a key bundle once one arrives.
   *
   * The data returned here is populated by the application, via {@link
   * storeRoomPendingKeyBundle}.
   *
   * @experimental
   * @param {RoomId} room_id
   * @returns {Promise<RoomPendingKeyBundleDetails | undefined>}
   */
  getPendingKeyBundleDetailsForRoom(room_id) {
    _assertClass(room_id, RoomId);
    const ret = wasm.olmmachine_getPendingKeyBundleDetailsForRoom(this.__wbg_ptr, room_id.__wbg_ptr);
    return ret;
  }
  /**
   * See if we have received an {@link https://github.com/matrix-org/matrix-spec-proposals/pull/4268|MSC4268}
   * room key bundle for the given room from the given user.
   *
   * Before calling this, the application must make sure that we have an
   * up-to-date copy of the inviter's cross-signing keys, so that we can
   * verify the device that sent us the key bundle data message. (For
   * now, the easiest way to do that is by calling {@link queryKeysForUsers}
   * for the inviter, and making the resultant request.)
   *
   * Returns either `undefined` if no suitable bundle has been received,
   * or an {@link StoredRoomKeyBundleData}, in which case, the bundle
   * should be downloaded, and then passed to {@link
   * receiveRoomKeyBundle}.
   *
   * @experimental
   * @param {RoomId} room_id
   * @param {UserId} inviter
   * @returns {Promise<StoredRoomKeyBundleData | undefined>}
   */
  getReceivedRoomKeyBundleData(room_id, inviter) {
    _assertClass(room_id, RoomId);
    _assertClass(inviter, UserId);
    const ret = wasm.olmmachine_getReceivedRoomKeyBundleData(this.__wbg_ptr, room_id.__wbg_ptr, inviter.__wbg_ptr);
    return ret;
  }
  /**
   * Get encryption info for a decrypted timeline event.
   *
   * This recalculates the `EncryptionInfo` data that is returned by
   * `decryptRoomEvent`, based on the current
   * verification status of the sender, etc.
   *
   * Returns an error for an unencrypted event.
   *
   * # Arguments
   *
   * * `event` - The event to get information for.
   * * `room_id` - The ID of the room where the event was sent to.
   *
   * # Returns
   *
   * {@link EncryptionInfo}
   * @param {string} event
   * @param {RoomId} room_id
   * @returns {Promise<EncryptionInfo>}
   */
  getRoomEventEncryptionInfo(event, room_id) {
    _assertClass(room_id, RoomId);
    const ptr0 = passStringToWasm0(event, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_getRoomEventEncryptionInfo(this.__wbg_ptr, ptr0, len0, room_id.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Get the stored room settings, such as the encryption algorithm or
   * whether to encrypt only for trusted devices.
   *
   * These settings can be modified via {@link setRoomSettings}.
   *
   * # Returns
   *
   * `Promise<RoomSettings|undefined>`
   * @param {RoomId} room_id
   * @returns {Promise<RoomSettings|undefined>}
   */
  getRoomSettings(room_id) {
    _assertClass(room_id, RoomId);
    const ret = wasm.olmmachine_getRoomSettings(this.__wbg_ptr, room_id.__wbg_ptr);
    return ret;
  }
  /**
   * Get all the secrets with the given secret_name we have currently
   * stored.
   * The only secret this will currently return is the
   * `m.megolm_backup.v1` secret.
   *
   * Usually you would just register a callback with
   * [`register_receive_secret_callback`], but if the client is shut down
   * before handling them, this method can be used to retrieve them.
   * This method should therefore be called at client startup to retrieve any
   * secrets received during the previous session.
   *
   * The secrets are guaranteed to have been received over a 1-to-1 encrypted
   * to_device message from one of the user's own verified devices.
   *
   * Returns a `Promise` for a `Set` of `String` corresponding to the secret
   * values.
   *
   * If the secret is valid and handled, the secret inbox should be cleared
   * by calling `delete_secrets_from_inbox`.
   * @param {string} secret_name
   * @returns {Promise<Set<string>>}
   */
  getSecretsFromInbox(secret_name) {
    const ptr0 = passStringToWasm0(secret_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_getSecretsFromInbox(this.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * Get a map holding all the devices of a user.
   *
   * ### Parameters
   *
   * * `user_id` - The unique ID of the user that the device belongs to.
   *
   * * `timeout_secs` - The amount of time we should wait for a `/keys/query`
   *   response before returning if the user's device list has been marked as
   *   stale. **Note**, this assumes that the requests from {@link
   *   OlmMachine.outgoingRequests} are being processed and sent out.
   *
   *   If unset, we will return immediately even if the device list is stale.
   *
   * ### Returns
   *
   * A {@link UserDevices} object.
   * @param {UserId} user_id
   * @param {number | null} [timeout_secs]
   * @returns {Promise<UserDevices>}
   */
  getUserDevices(user_id, timeout_secs) {
    _assertClass(user_id, UserId);
    const ret = wasm.olmmachine_getUserDevices(this.__wbg_ptr, user_id.__wbg_ptr, !isLikeNone(timeout_secs), isLikeNone(timeout_secs) ? 0 : timeout_secs);
    return ret;
  }
  /**
   * Get a verification request object with the given flow ID.
   * @param {UserId} user_id
   * @param {string} flow_id
   * @returns {VerificationRequest | undefined}
   */
  getVerificationRequest(user_id, flow_id) {
    _assertClass(user_id, UserId);
    const ptr0 = passStringToWasm0(flow_id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_getVerificationRequest(this.__wbg_ptr, user_id.__wbg_ptr, ptr0, len0);
    return ret === 0 ? void 0 : VerificationRequest.__wrap(ret);
  }
  /**
   * Get all the verification requests of a given user.
   * @param {UserId} user_id
   * @returns {VerificationRequest[]}
   */
  getVerificationRequests(user_id) {
    _assertClass(user_id, UserId);
    const ret = wasm.olmmachine_getVerificationRequests(this.__wbg_ptr, user_id.__wbg_ptr);
    return ret;
  }
  /**
   * Get a verification object for the given user ID with the given
   * flow ID (a to-device request ID if the verification has been
   * requested by a to-device request, or a room event ID if the
   * verification has been requested by a room event).
   *
   * It returns a “`Verification` object”, which is either a `Sas`
   * or `Qr` object.
   * @param {UserId} user_id
   * @param {string} flow_id
   * @returns {Sas | Qr | undefined}
   */
  getVerification(user_id, flow_id) {
    _assertClass(user_id, UserId);
    const ptr0 = passStringToWasm0(flow_id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_getVerification(this.__wbg_ptr, user_id.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Get whether we have previously downloaded all message keys for a
   * particular room from the key backup. Typically called in advance of
   * building a room key bundle.
   * @param {RoomId} room_id
   * @returns {Promise<boolean>}
   */
  hasDownloadedAllRoomKeys(room_id) {
    _assertClass(room_id, RoomId);
    const ret = wasm.olmmachine_hasDownloadedAllRoomKeys(this.__wbg_ptr, room_id.__wbg_ptr);
    return ret;
  }
  /**
   * Get the public parts of our Olm identity keys.
   * @returns {IdentityKeys}
   */
  get identityKeys() {
    const ret = wasm.olmmachine_identityKeys(this.__wbg_ptr);
    return IdentityKeys.__wrap(ret);
  }
  /**
   * Import the given room keys into our store.
   *
   * # Arguments
   *
   * * `backed_up_room_keys`: keys that were retrieved from backup and that
   *   should be added to our store (provided they are better than our
   *   current versions of those keys). Specifically, it should be a Map from
   *   {@link RoomId}, to a Map from session ID to a (decrypted) session data
   *   structure.
   *
   * * `progress_listener`: an optional callback that takes 3 arguments:
   *   `progress` (the number of keys that have successfully been imported),
   *   `total` (the total number of keys), and `failures` (the number of keys
   *   that failed to import), and returns nothing.
   *
   * # Returns
   *
   * A {@link RoomKeyImportResult}.
   * @param {Map<RoomId, Map<string, any>>} backed_up_room_keys
   * @param {(progress: bigint, total: bigint, failures: bigint) => void | undefined} progress_listener
   * @param {string} backup_version
   * @returns {Promise<RoomKeyImportResult>}
   */
  importBackedUpRoomKeys(backed_up_room_keys, progress_listener, backup_version) {
    const ptr0 = passStringToWasm0(backup_version, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_importBackedUpRoomKeys(this.__wbg_ptr, backed_up_room_keys, isLikeNone(progress_listener) ? 0 : addToExternrefTable0(progress_listener), ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Import our private cross signing keys.
   *
   * The keys should be provided as unpadded-base64-encoded strings.
   *
   * Returns a `CrossSigningStatus`.
   * @param {string | null} [master_key]
   * @param {string | null} [self_signing_key]
   * @param {string | null} [user_signing_key]
   * @returns {Promise<CrossSigningStatus>}
   */
  importCrossSigningKeys(master_key, self_signing_key, user_signing_key) {
    let ptr0, len0, ptr1, len1, ptr2, len2;
    try {
      ptr0 = isLikeNone(master_key) ? 0 : passStringToWasm0(master_key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = isLikeNone(self_signing_key) ? 0 : passStringToWasm0(self_signing_key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      ptr2 = isLikeNone(user_signing_key) ? 0 : passStringToWasm0(user_signing_key, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len2 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr2) {
        wasm.__wbindgen_free(ptr2, len2 * 1, 1);
      }
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_importCrossSigningKeys(this.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2, len2);
    return ret;
  }
  /**
   * Import the given room keys into our store.
   *
   * `exported_keys` is a JSON-encoded list of previously exported keys that
   * should be imported into our store. If we already have a better
   * version of a key, the key will _not_ be imported.
   *
   * `progress_listener` is a closure that takes 2 `BigInt` arguments:
   * `progress` and `total`, and returns nothing.
   *
   * Returns a {@link RoomKeyImportResult}.
   * @param {string} exported_room_keys
   * @param {(progress: bigint, total: bigint) => void} progress_listener
   * @returns {Promise<RoomKeyImportResult>}
   */
  importExportedRoomKeys(exported_room_keys, progress_listener) {
    const ptr0 = passStringToWasm0(exported_room_keys, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_importExportedRoomKeys(this.__wbg_ptr, ptr0, len0, progress_listener);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Import the given room keys into our store.
   *
   * Mostly, a deprecated alias for `importExportedRoomKeys`, though the
   * return type is different.
   *
   * Returns a String containing a JSON-encoded object, holding three
   * properties:
   *  * `total_count` (the total number of keys found in the export data).
   *  * `imported_count` (the number of keys that were imported).
   *  * `keys` (the keys that were imported; a map from room id to a map of
   *    the sender key to a list of session ids).
   *
   * @deprecated Use `importExportedRoomKeys` or `importBackedUpRoomKeys`.
   * @param {string} exported_room_keys
   * @param {(imported: bigint, total: bigint) => void} progress_listener
   * @returns {Promise<string>}
   */
  importRoomKeys(exported_room_keys, progress_listener) {
    const ptr0 = passStringToWasm0(exported_room_keys, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_importRoomKeys(this.__wbg_ptr, ptr0, len0, progress_listener);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Import and persists secrets from a {@link SecretsBundle}.
   *
   * This method will import all the private cross-signing keys and, if
   * available, the private part of a backup key and its accompanying
   * version into the store.
   *
   * **Warning**: Only import this from a trusted source, i.e. if an existing
   * device is sharing this with a new device. The imported cross-signing
   * keys will create a {@link OwnUserIdentity} and mark it as verified.
   *
   * The backup key will be persisted in the store and can be enabled using
   * the BackupMachine.
   *
   * The provided `SecretsBundle` is freed by this method; be careful not to
   * use it once this method has been called.
   * @param {SecretsBundle} bundle
   * @returns {Promise<void>}
   */
  importSecretsBundle(bundle) {
    _assertClass(bundle, SecretsBundle);
    var ptr0 = bundle.__destroy_into_raw();
    const ret = wasm.olmmachine_importSecretsBundle(this.__wbg_ptr, ptr0);
    return ret;
  }
  /**
   * Create a new `OlmMachine` backed by an existing store.
   *
   * # Arguments
   *
   * * `user_id` - represents the unique ID of the user that owns this
   * machine.
   *
   * * `device_id` - represents the unique ID of the device
   * that owns this machine.
   *
   * * `store_handle` - the connection to the crypto store to be used for
   *   this machine.
   *
   * * `logger` - Optional logger to use for all operations on this machine.
   *   An instance of `JsLogger`.
   *
   * * `ca_certs_pem` - Optional PEM-formatted string that provides CA
   *   certificates. These will be used to check X.509 signatures on user
   *   identities. Any user identity that has a valid signature according to
   *   the supplied CAs will be considered verified, without any manual
   *
   * * `raw_x509_signer` - Optional async function for signing some data with
   *   an X.509 certificate. Used to sign the user's identity so compatible
   *   clients will recognise this user as verified without manual
   *   verification taking place. If you supply this you must also supply
   *   raw_x509_validity.
   *
   * * `raw_x509_validity` - Optional function returning the validity period
   *   of the X.509 certificate used for signing, as the number of
   *   milliseconds since the Unix epoch. If you supply this you must also
   *   supply raw_x509_signer.
   * @param {UserId} user_id
   * @param {DeviceId} device_id
   * @param {StoreHandle} store_handle
   * @param {JsLogger} [logger]
   * @param {String} [ca_certs_pem]
   * @param {(item: Uint8Array) => Promise<{ signature_bytes: Uint8Array, certificate_chain: string }>} [raw_x509_signer]
   * @param {() => number} [raw_x509_validity]
   * @returns {Promise<OlmMachine>}
   */
  static initFromStore(user_id, device_id, store_handle, logger, ca_certs_pem, raw_x509_signer, raw_x509_validity) {
    _assertClass(user_id, UserId);
    _assertClass(device_id, DeviceId);
    _assertClass(store_handle, StoreHandle);
    var ptr0 = isLikeNone(ca_certs_pem) ? 0 : passStringToWasm0(ca_certs_pem, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_initFromStore(user_id.__wbg_ptr, device_id.__wbg_ptr, store_handle.__wbg_ptr, isLikeNone(logger) ? 0 : addToExternrefTable0(logger), ptr0, len0, isLikeNone(raw_x509_signer) ? 0 : addToExternrefTable0(raw_x509_signer), isLikeNone(raw_x509_validity) ? 0 : addToExternrefTable0(raw_x509_validity));
    return ret;
  }
  /**
   * Create a new `OlmMachine`.
   *
   * The created machine will keep the encryption keys either in a IndexedDB
   * based store, or in a memory store and once the objects is dropped,
   * the keys will be lost.
   *
   * # Arguments
   *
   * * `user_id` - represents the unique ID of the user that owns this
   * machine.
   *
   * * `device_id` - represents the unique ID of the device
   * that owns this machine.
   *
   * * `store_name` - The name that should be used to open the IndexedDB
   *   based database. If this isn't provided, a memory-only store will be
   *   used. *Note* the memory-only store will lose your E2EE keys when the
   *   `OlmMachine` gets dropped.
   *
   * * `store_passphrase` - The passphrase that should be used to encrypt the
   *   IndexedDB-based store.
   *
   * * `logger` - Optional logger to use for all operations on this machine.
   *   An instance of `JsLogger`.
   *
   * * `ca_certs_pem` - Optional PEM-formatted string that provides CA
   *   certificates. These will be used to check X.509 signatures on user
   *   identities. Any user identity that has a valid signature according to
   *   the supplied CAs will be considered verified, without any manual
   *   verification taking place. A PEM-formatted string.
   *
   * * `raw_x509_signer` - Optional async function for signing some data with
   *   an X.509 certificate. Used to sign the user's identity so compatible
   *   clients will recognise this user as verified without manual
   *   verification taking place. If you supply this you must also supply
   *   raw_x509_validity.
   *
   * * `raw_x509_validity` - Optional function returning the validity period
   *   of the X.509 certificate used for signing, as the number of
   *   milliseconds since the Unix epoch. If you supply this you must also
   *   supply raw_x509_signer.
   * @param {UserId} user_id
   * @param {DeviceId} device_id
   * @param {string} [store_name]
   * @param {string} [store_passphrase]
   * @param {JsLogger} [logger]
   * @param {String} [ca_certs_pem]
   * @param {(item: Uint8Array) => Promise<{ signature_bytes: Uint8Array, certificate_chain: string }>} [raw_x509_signer]
   * @param {() => number} [raw_x509_validity]
   * @returns {Promise<OlmMachine>}
   */
  static initialize(user_id, device_id, store_name, store_passphrase, logger, ca_certs_pem, raw_x509_signer, raw_x509_validity) {
    _assertClass(user_id, UserId);
    _assertClass(device_id, DeviceId);
    let ptr0, len0, ptr1, len1, ptr2, len2;
    try {
      ptr0 = isLikeNone(store_name) ? 0 : passStringToWasm0(store_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = isLikeNone(store_passphrase) ? 0 : passStringToWasm0(store_passphrase, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      ptr2 = isLikeNone(ca_certs_pem) ? 0 : passStringToWasm0(ca_certs_pem, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len2 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr2) {
        wasm.__wbindgen_free(ptr2, len2 * 1, 1);
      }
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_initialize(user_id.__wbg_ptr, device_id.__wbg_ptr, ptr0, len0, ptr1, len1, isLikeNone(logger) ? 0 : addToExternrefTable0(logger), ptr2, len2, isLikeNone(raw_x509_signer) ? 0 : addToExternrefTable0(raw_x509_signer), isLikeNone(raw_x509_validity) ? 0 : addToExternrefTable0(raw_x509_validity));
    return ret;
  }
  /**
   * Invalidate the currently active outbound group session for the
   * given room.
   *
   * Returns true if a session was invalidated, false if there was
   * no session to invalidate.
   * @param {RoomId} room_id
   * @returns {Promise<boolean>}
   */
  invalidateGroupSession(room_id) {
    _assertClass(room_id, RoomId);
    const ret = wasm.olmmachine_invalidateGroupSession(this.__wbg_ptr, room_id.__wbg_ptr);
    return ret;
  }
  /**
   * Are we able to encrypt room keys.
   *
   * This returns true if we have an active `BackupKey` and backup version
   * registered with the state machine.
   *
   * Returns `Promise<boolean>`.
   * @returns {Promise<boolean>}
   */
  isBackupEnabled() {
    const ret = wasm.olmmachine_isBackupEnabled(this.__wbg_ptr);
    return ret;
  }
  /**
   * Mark all tracked users as dirty.
   *
   * All users *whose device lists we are tracking* are flagged as needing a
   * key query. Users whose devices we are not tracking are ignored.
   * @returns {Promise<void>}
   */
  markAllTrackedUsersAsDirty() {
    const ret = wasm.olmmachine_markAllTrackedUsersAsDirty(this.__wbg_ptr);
    return ret;
  }
  /**
   * Mark the request with the given request ID as sent (see
   * `outgoing_requests`).
   *
   * Arguments are:
   *
   * * `request_id` represents the unique ID of the request that was sent
   *   out. This is needed to couple the response with the now sent out
   *   request.
   * * `response_type` represents the type of the request that was sent out.
   * * `response` represents the response that was received from the server
   *   after the outgoing request was sent out.
   * @param {string} request_id
   * @param {RequestType} request_type
   * @param {string} response
   * @returns {Promise<true>}
   */
  markRequestAsSent(request_id, request_type, response) {
    const val3 = +request_type;
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passStringToWasm0(request_id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passStringToWasm0(response, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_markRequestAsSent(this.__wbg_ptr, ptr0, len0, val3, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Constructor will always fail. To create a new `OlmMachine`, please use
   * the `initialize` method.
   *
   * Why this pattern? `initialize` returns a `Promise`. Returning a
   * `Promise` from a constructor is not idiomatic in JavaScript.
   */
  constructor() {
    const ret = wasm.olmmachine_new();
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    OlmMachineFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get the outgoing requests that need to be sent out.
   *
   * This returns a list of values, each of which can be any of:
   *   * {@link KeysUploadRequest},
   *   * {@link KeysQueryRequest},
   *   * {@link KeysClaimRequest},
   *   * {@link ToDeviceRequest},
   *   * {@link SignatureUploadRequest},
   *   * {@link RoomMessageRequest}, or
   *   * {@link KeysBackupRequest}.
   *
   * Those requests need to be sent out to the server and the
   * responses need to be passed back to the state machine
   * using {@link OlmMachine.markRequestAsSent}.
   * @returns {Promise<OutgoingRequest[]>}
   */
  outgoingRequests() {
    const ret = wasm.olmmachine_outgoingRequests(this.__wbg_ptr);
    return ret;
  }
  /**
   * Push a secret to all of our other verified devices
   *
   * This function assumes that we already have Olm sessions with the other
   * devices.  This can be done by calling {@link
   * OlmMachine.getMissingSessions}.
   *
   * # Arguments
   *
   * * `secret_name` - The name of the secret to push.
   * @param {string} name
   * @returns {Promise<any>}
   */
  pushSecretToVerifiedDevices(name) {
    const ptr0 = passStringToWasm0(name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_pushSecretToVerifiedDevices(this.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * Generate an "out-of-band" key query request for the given set of users.
   *
   * This can be useful if we need the results from `getIdentity` or
   * `getUserDevices` to be as up-to-date as possible.
   *
   * Returns a `KeysQueryRequest` object. The response of the request should
   * be passed to the `OlmMachine` with the `mark_request_as_sent`.
   *
   * Items inside `users` will be invalidated by this method. Be careful not
   * to use the `UserId`s after this method has been called.
   * @param {UserId[]} users
   * @returns {KeysQueryRequest}
   */
  queryKeysForUsers(users) {
    const ptr0 = passArrayJsValueToWasm0(users, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_queryKeysForUsers(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return KeysQueryRequest.__wrap(ret[0]);
  }
  /**
   * Import the message keys from a downloaded room key bundle.
   *
   * After {@link getReceivedRoomKeyBundleData} returns a truthy result, the
   * media file should be downloaded and then passed into this method to
   * actually do the import.
   *
   * @experimental
   * @param {StoredRoomKeyBundleData} bundle_data
   * @param {Uint8Array | number[]} encrypted_bundle
   * @returns {Promise<undefined>}
   */
  receiveRoomKeyBundle(bundle_data, encrypted_bundle) {
    let ptr0, ptr1, len1;
    try {
      _assertClass(bundle_data, StoredRoomKeyBundleData);
      ptr0 = bundle_data.__destroy_into_raw();
      ptr1 = passArray8ToWasm0(encrypted_bundle, wasm.__wbindgen_malloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) wasm.__wbg_storedroomkeybundledata_free(ptr0, 1);
      throw e;
    }
    const ret = wasm.olmmachine_receiveRoomKeyBundle(this.__wbg_ptr, ptr0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Handle the changes to the end-to-end encryption state we received from
   * a [MSC4186](https://github.com/matrix-org/matrix-spec-proposals/pull/4186)
   * (simplified sliding sync) response.
   *
   * This behaves exactly like {@link receiveSyncChanges}, except for the
   * handling of `one_time_keys_counts`: under MSC4186 semantics, a missing
   * entry for an algorithm means that the number of keys on the server is
   * *unchanged*, rather than zero.
   *
   * This is therefore also the method to use when the caller has no
   * information about the one-time key counts, for example because it is
   * processing only the to-device events or the device list changes from a
   * sync response.
   *
   * # Arguments
   *
   * * `to_device_events`: the JSON-encoded to-device events from the sync
   *   response
   * * `changed_devices`: the mapping of changed and left devices, from the
   *   sync response
   * * `one_time_keys_counts`: The number of one-time keys on the server,
   *   from the sync response. A `Map` from string (encryption algorithm) to
   *   number (number of keys). A missing entry means "unchanged".
   * * `unused_fallback_keys`: Optionally, a `Set` of unused fallback keys on
   *   the server, from the sync response. If this is set, it is used to
   *   determine if new fallback keys should be uploaded.
   * * `decryption_settings`: Optionally, the settings to use when decrypting
   *   to-device events. If not set, to-device events will be decrypted with
   *   a {@link TrustRequirement} of `Untrusted`.
   *
   * # Returns
   *
   * A list of values, each of which can be any of:
   *   * {@link DecryptedToDeviceEvent}
   *   * {@link PlainTextToDeviceEvent}
   *   * {@link UTDToDeviceEvent}
   *   * {@link InvalidToDeviceEvent}
   * @param {string} to_device_events
   * @param {DeviceLists} changed_devices
   * @param {Map<string, number>} one_time_keys_counts
   * @param {Set<string>} [unused_fallback_keys]
   * @param {DecryptionSettings} [decryption_settings]
   * @returns {Promise<ProcessedToDeviceEvent[]>}
   */
  receiveSyncChangesMsc4186(to_device_events, changed_devices, one_time_keys_counts, unused_fallback_keys, decryption_settings) {
    _assertClass(changed_devices, DeviceLists);
    let ptr0, len0, ptr1 = 0;
    try {
      ptr0 = passStringToWasm0(to_device_events, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      if (!isLikeNone(decryption_settings)) {
        _assertClass(decryption_settings, DecryptionSettings);
        ptr1 = decryption_settings.__destroy_into_raw();
      }
    } catch (e) {
      if (ptr1) wasm.__wbg_decryptionsettings_free(ptr1, 1);
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_receiveSyncChangesMsc4186(this.__wbg_ptr, ptr0, len0, changed_devices.__wbg_ptr, one_time_keys_counts, isLikeNone(unused_fallback_keys) ? 0 : addToExternrefTable0(unused_fallback_keys), ptr1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Handle to-device events and one-time key counts from a sync
   * response.
   *
   * This will decrypt and handle to-device events returning the
   * decrypted versions of them.
   *
   * To decrypt an event from the room timeline call
   * `decrypt_room_event`.
   *
   * # Arguments
   *
   * * `to_device_events`: the JSON-encoded to-device evens from the `/sync`
   *   response
   * * `changed_devices`: the mapping of changed and left devices, from the
   *   `/sync` response
   * * `one_time_keys_counts`: The number of one-time keys on the server,
   *   from the `/sync` response. A `Map` from string (encryption algorithm)
   *   to number (number of keys). Following the sync v2 semantics, a missing
   *   entry for an algorithm means that there are *zero* keys of that type
   *   on the server. If the caller has no information about the key counts
   *   (for example, because it is processing only part of a sync response),
   *   it should use {@link receiveSyncChangesMsc4186} instead.
   * * `unused_fallback_keys`: Optionally, a `Set` of unused fallback keys on
   *   the server, from the `/sync` response. If this is set, it is used to
   *   determine if new fallback keys should be uploaded.
   * * `decryption_settings`: Optionally, the settings to use when decrypting
   *   to-device events. If not set, to-device events will be decrypted with
   *   a {@link TrustRequirement} of `Untrusted`.
   *
   * # Returns
   *
   * A list of values, each of which can be any of:
   *   * {@link DecryptedToDeviceEvent}
   *   * {@link PlainTextToDeviceEvent}
   *   * {@link UTDToDeviceEvent}
   *   * {@link InvalidToDeviceEvent}
   * @param {string} to_device_events
   * @param {DeviceLists} changed_devices
   * @param {Map<string, number>} one_time_keys_counts
   * @param {Set<string>} [unused_fallback_keys]
   * @param {DecryptionSettings} [decryption_settings]
   * @returns {Promise<ProcessedToDeviceEvent[]>}
   */
  receiveSyncChanges(to_device_events, changed_devices, one_time_keys_counts, unused_fallback_keys, decryption_settings) {
    _assertClass(changed_devices, DeviceLists);
    let ptr0, len0, ptr1 = 0;
    try {
      ptr0 = passStringToWasm0(to_device_events, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      if (!isLikeNone(decryption_settings)) {
        _assertClass(decryption_settings, DecryptionSettings);
        ptr1 = decryption_settings.__destroy_into_raw();
      }
    } catch (e) {
      if (ptr1) wasm.__wbg_decryptionsettings_free(ptr1, 1);
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_receiveSyncChanges(this.__wbg_ptr, ptr0, len0, changed_devices.__wbg_ptr, one_time_keys_counts, isLikeNone(unused_fallback_keys) ? 0 : addToExternrefTable0(unused_fallback_keys), ptr1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Receive a verification event.
   *
   * This method can be used to pass verification events that are happening
   * in rooms to the `OlmMachine`. The event should be in the decrypted form.
   * @param {string} event
   * @param {RoomId} room_id
   * @returns {Promise<void>}
   */
  receiveVerificationEvent(event, room_id) {
    _assertClass(room_id, RoomId);
    const ptr0 = passStringToWasm0(event, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_receiveVerificationEvent(this.__wbg_ptr, ptr0, len0, room_id.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Register a callback which will be called whenever there is an update to
   * a device.
   *
   * `callback` should be a function that takes a single argument (an array
   * of user IDs as strings) and returns a Promise.
   * @param {(userIds: string[]) => Promise<void>} callback
   */
  registerDevicesUpdatedCallback(callback) {
    wasm.olmmachine_registerDevicesUpdatedCallback(this.__wbg_ptr, callback);
  }
  /**
   * Register a callback which will be called whenever a secret
   * (`m.secret.send`) is received.
   *
   * The only secret this will currently broadcast is the
   * `m.megolm_backup.v1` (the cross signing secrets are handled internally).
   *
   * To request a secret from other devices, a client sends an
   * `m.secret.request` device event with `action` set to `request` and
   * `name` set to the identifier of the secret. A device that wishes to
   * share the secret will reply with an `m.secret.send` event, encrypted
   * using olm.
   *
   * The secrets are guaranteed to have been received over a 1-to-1 encrypted
   * to_device message from a one of the user's own verified devices.
   *
   * See https://matrix-org.github.io/matrix-rust-sdk/matrix_sdk_crypto/store/struct.Store.html#method.secrets_stream for more information.
   *
   * `callback` should be a function that takes 2 arguments: the secret name
   * (string) and value (string).
   *
   * **Note**: if the secret is valid and handled on the javascript side, the
   * secret inbox should be cleared by calling
   * `delete_secrets_from_inbox`.
   * @param {(name: string, value: string) => Promise<void>} callback
   */
  registerReceiveSecretCallback(callback) {
    wasm.olmmachine_registerReceiveSecretCallback(this.__wbg_ptr, callback);
  }
  /**
   * Register a callback which will be called whenever there is an update to
   * a room key.
   *
   * `callback` should be a function that takes a single argument (an array
   * of {@link RoomKeyInfo}) and returns a Promise.
   * @param {(info: RoomKeyInfo[]) => Promise<void>} callback
   */
  registerRoomKeyUpdatedCallback(callback) {
    wasm.olmmachine_registerRoomKeyUpdatedCallback(this.__wbg_ptr, callback);
  }
  /**
   * Register a callback which will be called whenever we receive a
   * notification that some room keys have been withheld.
   *
   * `callback` should be a function that takes a single argument (an array
   * of {@link RoomKeyWithheldInfo}) and returns a Promise.
   * @param {(info: RoomKeyWithheldInfo[]) => Promise<void>} callback
   */
  registerRoomKeysWithheldCallback(callback) {
    wasm.olmmachine_registerRoomKeysWithheldCallback(this.__wbg_ptr, callback);
  }
  /**
   * Register a callback which will be called whenever there is an update to
   * a user identity.
   *
   * `callback` should be a function that takes a single argument (a {@link
   * UserId}) and returns a Promise.
   * @param {(id: UserId) => Promise<void>} callback
   */
  registerUserIdentityUpdatedCallback(callback) {
    wasm.olmmachine_registerUserIdentityUpdatedCallback(this.__wbg_ptr, callback);
  }
  /**
   * Request missing local secrets from our other trusted devices.
   *
   * "Local secrets" refers to secrets which can be shared between trusted
   * devices, such as private cross-signing keys, and the megolm backup
   * decryption key.
   *
   * This method will cause the sdk to generated outgoing secret requests
   * (`m.secret.request`) to get the missing secrets. These requests will
   * then be returned by a future call to {@link
   * OlmMachine#outgoingRequests}.
   *
   * # Returns
   *
   * A `Promise` for a `bool` result, which will be true if  secrets were
   * missing, and a request was generated.
   * @returns {Promise<boolean>}
   */
  requestMissingSecretsIfNeeded() {
    const ret = wasm.olmmachine_requestMissingSecretsIfNeeded(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the number of backed up room keys and the total number of room keys.
   * Returns a {@link RoomKeyCounts}.
   * @returns {Promise<RoomKeyCounts>}
   */
  roomKeyCounts() {
    const ret = wasm.olmmachine_roomKeyCounts(this.__wbg_ptr);
    return ret;
  }
  /**
   * Whether room key forwarding is enabled.
   *
   * If room key forwarding is enabled, we will automatically reply to
   * incoming `m.room_key_request` messages from verified devices by
   * forwarding the requested key (if we have it).
   * @returns {boolean}
   */
  get roomKeyForwardingEnabled() {
    const ret = wasm.olmmachine_roomKeyForwardingEnabled(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Whether automatic transmission of room key requests is enabled.
   *
   * Room key requests allow the device to request room keys that it might
   * have missed in the original share using `m.room_key_request`
   * events.
   * @returns {boolean}
   */
  get roomKeyRequestsEnabled() {
    const ret = wasm.olmmachine_roomKeyRequestsEnabled(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Store the backup decryption key in the crypto store.
   *
   * This is useful if the client wants to support gossiping of the backup
   * key.
   *
   * Returns `Promise<void>`.
   * @param {BackupDecryptionKey} decryption_key
   * @param {string} version
   * @returns {Promise<void>}
   */
  saveBackupDecryptionKey(decryption_key, version) {
    _assertClass(decryption_key, BackupDecryptionKey);
    const ptr0 = passStringToWasm0(version, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_saveBackupDecryptionKey(this.__wbg_ptr, decryption_key.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * Record that we have downloaded all message keys for the given room.
   * @param {RoomId} room_id
   * @returns {Promise<void>}
   */
  setHasDownloadedAllRoomKeys(room_id) {
    _assertClass(room_id, RoomId);
    const ret = wasm.olmmachine_setHasDownloadedAllRoomKeys(this.__wbg_ptr, room_id.__wbg_ptr);
    return ret;
  }
  /**
   * Store encryption settings for the given room.
   *
   * This method checks if the new settings are "safe" -- ie, that they do
   * not represent a downgrade in encryption security from any previous
   * settings. Attempts to downgrade security will result in an error.
   *
   * If the settings are valid, they will be persisted to the crypto store.
   * These settings are not used directly by this library, but the saved
   * settings can be retrieved via {@link getRoomSettings}.
   * @param {RoomId} room_id
   * @param {RoomSettings} room_settings
   * @returns {Promise<void>}
   */
  setRoomSettings(room_id, room_settings) {
    _assertClass(room_id, RoomId);
    _assertClass(room_settings, RoomSettings);
    const ret = wasm.olmmachine_setRoomSettings(this.__wbg_ptr, room_id.__wbg_ptr, room_settings.__wbg_ptr);
    return ret;
  }
  /**
   * Enable or disable room key forwarding.
   * @param {boolean} enabled
   */
  set roomKeyForwardingEnabled(enabled) {
    wasm.olmmachine_set_roomKeyForwardingEnabled(this.__wbg_ptr, enabled);
  }
  /**
   * Enable or disable automatic transmission of room key requests.
   * @param {boolean} enabled
   */
  set roomKeyRequestsEnabled(enabled) {
    wasm.olmmachine_set_roomKeyRequestsEnabled(this.__wbg_ptr, enabled);
  }
  /**
   * Collect the devices belonging to the given user, and send the details
   * of a room key bundle to those devices.
   *
   * Returns a list of to-device requests which must be sent.
   *
   * @experimental
   * @param {UserId} user
   * @param {RoomId} room
   * @param {string} url
   * @param {string | null | undefined} media_encryption_info
   * @param {CollectStrategy} sharing_strategy
   * @returns {Promise<ToDeviceRequest[]>}
   */
  shareRoomKeyBundleData(user, room, url, media_encryption_info, sharing_strategy) {
    _assertClass(user, UserId);
    _assertClass(room, RoomId);
    let ptr0, len0, ptr1, len1, ptr2;
    try {
      ptr0 = passStringToWasm0(url, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = isLikeNone(media_encryption_info) ? 0 : passStringToWasm0(media_encryption_info, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      _assertClass(sharing_strategy, CollectStrategy);
      ptr2 = sharing_strategy.__destroy_into_raw();
    } catch (e) {
      if (ptr2) wasm.__wbg_collectstrategy_free(ptr2, 1);
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.olmmachine_shareRoomKeyBundleData(this.__wbg_ptr, user.__wbg_ptr, room.__wbg_ptr, ptr0, len0, ptr1, len1, ptr2);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Get to-device requests to share a room key with users in a room.
   *
   * `room_id` is the room ID. `users` is an array of `UserId`
   * objects. `encryption_settings` are an `EncryptionSettings`
   * object.
   *
   * Note: Care should be taken that only one such request at a
   * time is in flight for the same room, e.g. using a lock.
   *
   * Returns an array of `ToDeviceRequest`s.
   *
   * Items inside `users` will be invalidated by this method. Be careful not
   * to use the `UserId`s after this method has been called.
   * @param {RoomId} room_id
   * @param {UserId[]} users
   * @param {EncryptionSettings} encryption_settings
   * @returns {Promise<ToDeviceRequest[]>}
   */
  shareRoomKey(room_id, users, encryption_settings) {
    _assertClass(room_id, RoomId);
    _assertClass(encryption_settings, EncryptionSettings);
    const ptr0 = passArrayJsValueToWasm0(users, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_shareRoomKey(this.__wbg_ptr, room_id.__wbg_ptr, ptr0, len0, encryption_settings.__wbg_ptr);
    return ret;
  }
  /**
   * Sign the given message using our device key and if available
   * cross-signing master key.
   * @param {string} message
   * @returns {Promise<Signatures>}
   */
  sign(message) {
    const ptr0 = passStringToWasm0(message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_sign(this.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * Store the fact that we have accepted an invitation to the given room, so
   * should accept a key bundle if one arrives soon.
   *
   * This should be called whenever we join a room following an invite, but
   * it has no effect other than that the room will be returned by a future
   * call to {@link getPendingKeyBundleDetailsForRoom}.
   *
   * @experimental
   * @param {RoomId} room_id
   * @param {UserId} inviter
   * @returns {Promise<void>}
   */
  storeRoomPendingKeyBundle(room_id, inviter) {
    _assertClass(room_id, RoomId);
    _assertClass(inviter, UserId);
    const ret = wasm.olmmachine_storeRoomPendingKeyBundle(this.__wbg_ptr, room_id.__wbg_ptr, inviter.__wbg_ptr);
    return ret;
  }
  /**
   * Get the list of users whose devices we are currently tracking.
   *
   * A user can be marked for tracking using the
   * [`update_tracked_users`](#method.update_tracked_users) method.
   *
   * Returns a `Set<UserId>`.
   * @returns {Promise<Set<UserId>>}
   */
  trackedUsers() {
    const ret = wasm.olmmachine_trackedUsers(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Update the list of tracked users.
   *
   * The OlmMachine maintains a list of users whose devices we are keeping
   * track of: these are known as "tracked users". These must be users
   * that we share a room with, so that the server sends us updates for
   * their device lists.
   *
   * # Arguments
   *
   * * `users` - An array of user ids that should be added to the list of
   *   tracked users
   *
   * Any users that hadn't been seen before will be flagged for a key query
   * immediately, and whenever `receive_sync_changes` receives a
   * "changed" notification for that user in the future.
   *
   * Users that were already in the list are unaffected.
   *
   * Items inside `users` will be invalidated by this method. Be careful not
   * to use the `UserId`s after this method has been called.
   * @param {UserId[]} users
   * @returns {Promise<void>}
   */
  updateTrackedUsers(users) {
    const ptr0 = passArrayJsValueToWasm0(users, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.olmmachine_updateTrackedUsers(this.__wbg_ptr, ptr0, len0);
    return ret;
  }
  /**
   * The unique user ID that owns this `OlmMachine` instance.
   * @returns {UserId}
   */
  get userId() {
    const ret = wasm.olmmachine_userId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * Check if the given backup has been verified by us or by another of our
   * devices that we trust.
   *
   * The `backup_info` should be a Javascript object with the following
   * format:
   *
   * ```json
   * {
   *     "algorithm": "m.megolm_backup.v1.curve25519-aes-sha2",
   *     "auth_data": {
   *         "public_key":"XjhWTCjW7l59pbfx9tlCBQolfnIQWARoKOzjTOPSlWM",
   *         "signatures": {}
   *     }
   * }
   * ```
   *
   * Returns a {@link SignatureVerification} object.
   * @param {any} backup_info
   * @returns {Promise<SignatureVerification>}
   */
  verifyBackup(backup_info) {
    const ret = wasm.olmmachine_verifyBackup(this.__wbg_ptr, backup_info);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
};
if (Symbol.dispose) OlmMachine.prototype[Symbol.dispose] = OlmMachine.prototype.free;
var OtherUserIdentity = class _OtherUserIdentity {
  static __wrap(ptr) {
    const obj = Object.create(_OtherUserIdentity.prototype);
    obj.__wbg_ptr = ptr;
    OtherUserIdentityFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    OtherUserIdentityFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_otheruseridentity_free(ptr, 0);
  }
  /**
   * Was this identity verified since initial observation and is not anymore?
   *
   * Such a violation should be reported to the local user by the
   * application, and resolved by
   *
   * - Verifying the new identity with {@link requestVerification}, or:
   * - Withdrawing the verification requirement with {@link
   *   withdrawVerification}.
   * @returns {boolean}
   */
  hasVerificationViolation() {
    const ret = wasm.otheruseridentity_hasVerificationViolation(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Has the identity changed in a way that requires approval from the user?
   *
   * A user identity needs approval if it changed after the crypto machine
   * has already observed ("pinned") a different identity for that user,
   * unless it is an explicitly verified identity (using for example
   * interactive verification).
   *
   * This situation can be resolved by:
   *
   * - Verifying the new identity with {@link requestVerification}, or:
   * - Updating the pin to the new identity with {@link pinCurrentMasterKey}.
   * @returns {boolean}
   */
  identityNeedsUserApproval() {
    const ret = wasm.otheruseridentity_identityNeedsUserApproval(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this user identity verified?
   * @returns {boolean}
   */
  isVerified() {
    const ret = wasm.otheruseridentity_isVerified(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get the master key of the identity.
   * @returns {string}
   */
  get masterKey() {
    let deferred2_0;
    let deferred2_1;
    try {
      const ret = wasm.otheruseridentity_masterKey(this.__wbg_ptr);
      var ptr1 = ret[0];
      var len1 = ret[1];
      if (ret[3]) {
        ptr1 = 0;
        len1 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred2_0 = ptr1;
      deferred2_1 = len1;
      return getStringFromWasm0(ptr1, len1);
    } finally {
      wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
    }
  }
  /**
   * Pin the current identity (public part of the master signing key).
   * @returns {Promise<void>}
   */
  pinCurrentMasterKey() {
    const ret = wasm.otheruseridentity_pinCurrentMasterKey(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a `VerificationRequest` object after the verification
   * request content has been sent out.
   * @param {RoomId} room_id
   * @param {EventId} request_event_id
   * @param {VerificationMethod[]} [methods]
   * @returns {VerificationRequest}
   */
  requestVerification(room_id, request_event_id, methods) {
    _assertClass(room_id, RoomId);
    _assertClass(request_event_id, EventId);
    let ptr0 = 0, len0 = 0;
    try {
      if (!isLikeNone(methods)) {
        len0 = methods.length;
        ptr0 = wasm.__wbindgen_malloc(len0 * 8, 8) >>> 0;
        const view0 = getDataViewMemory0();
        for (let j0 = 0; j0 < len0; j0++) {
          const e0 = methods[j0];
          const p0 = ptr0 + j0 * 8;
          view0.setFloat64(p0 + 0, e0, true);
        }
      }
    } catch (e) {
      if (ptr0) wasm.__wbindgen_free(ptr0, len0 * 8, 8);
      throw e;
    }
    const ret = wasm.otheruseridentity_requestVerification(this.__wbg_ptr, room_id.__wbg_ptr, request_event_id.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return VerificationRequest.__wrap(ret[0]);
  }
  /**
   * Get the self-signing key of the identity.
   * @returns {string}
   */
  get selfSigningKey() {
    let deferred2_0;
    let deferred2_1;
    try {
      const ret = wasm.otheruseridentity_selfSigningKey(this.__wbg_ptr);
      var ptr1 = ret[0];
      var len1 = ret[1];
      if (ret[3]) {
        ptr1 = 0;
        len1 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred2_0 = ptr1;
      deferred2_1 = len1;
      return getStringFromWasm0(ptr1, len1);
    } finally {
      wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
    }
  }
  /**
   * Send a verification request to the given user.
   *
   * The returned content needs to be sent out into a DM room with the given
   * user.
   *
   * After the content has been sent out a VerificationRequest can be started
   * with the `request_verification` method.
   * @param {VerificationMethod[]} [methods]
   * @returns {string}
   */
  verificationRequestContent(methods) {
    let deferred3_0;
    let deferred3_1;
    try {
      let ptr0 = 0, len0 = 0;
      try {
        if (!isLikeNone(methods)) {
          len0 = methods.length;
          ptr0 = wasm.__wbindgen_malloc(len0 * 8, 8) >>> 0;
          const view0 = getDataViewMemory0();
          for (let j0 = 0; j0 < len0; j0++) {
            const e0 = methods[j0];
            const p0 = ptr0 + j0 * 8;
            view0.setFloat64(p0 + 0, e0, true);
          }
        }
      } catch (e) {
        if (ptr0) wasm.__wbindgen_free(ptr0, len0 * 8, 8);
        throw e;
      }
      const ret = wasm.otheruseridentity_verificationRequestContent(this.__wbg_ptr, ptr0, len0);
      var ptr2 = ret[0];
      var len2 = ret[1];
      if (ret[3]) {
        ptr2 = 0;
        len2 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred3_0 = ptr2;
      deferred3_1 = len2;
      return getStringFromWasm0(ptr2, len2);
    } finally {
      wasm.__wbindgen_free(deferred3_0, deferred3_1, 1);
    }
  }
  /**
   * Manually verify this user.
   *
   * This method will attempt to sign the user identity using our private
   * cross signing key.
   *
   * This method fails if we don't have the private part of our user-signing
   * key.
   *
   * Returns a request that needs to be sent out for the user to be marked as
   * verified.
   * @returns {Promise<SignatureUploadRequest>}
   */
  verify() {
    const ret = wasm.otheruseridentity_verify(this.__wbg_ptr);
    return ret;
  }
  /**
   * True if we verified this identity (with any own identity, at any
   * point).
   *
   * To set this latch back to false, call {@link withdrawVerification}.
   * @returns {boolean}
   */
  wasPreviouslyVerified() {
    const ret = wasm.otheruseridentity_wasPreviouslyVerified(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Remove the requirement for this identity to be verified.
   *
   * If an identity was previously verified and is not anymore it will be
   * reported to the user. In order to remove this notice users have to
   * verify again or to withdraw the verification requirement.
   * @returns {Promise<void>}
   */
  withdrawVerification() {
    const ret = wasm.otheruseridentity_withdrawVerification(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) OtherUserIdentity.prototype[Symbol.dispose] = OtherUserIdentity.prototype.free;
var OutboundCreationResult = class _OutboundCreationResult {
  static __wrap(ptr) {
    const obj = Object.create(_OutboundCreationResult.prototype);
    obj.__wbg_ptr = ptr;
    OutboundCreationResultFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    OutboundCreationResultFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_outboundcreationresult_free(ptr, 0);
  }
  /**
   * The established ECIES channel.
   * @returns {EstablishedEcies}
   */
  get channel() {
    const ret = wasm.__wbg_get_outboundcreationresult_channel(this.__wbg_ptr);
    return EstablishedEcies.__wrap(ret);
  }
  /**
   * The initial encrypted message.
   * @returns {string}
   */
  get initial_message() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_outboundcreationresult_initial_message(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The established ECIES channel.
   * @param {EstablishedEcies} arg0
   */
  set channel(arg0) {
    _assertClass(arg0, EstablishedEcies);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_outboundcreationresult_channel(this.__wbg_ptr, ptr0);
  }
  /**
   * The initial encrypted message.
   * @param {string} arg0
   */
  set initial_message(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_outboundcreationresult_initial_message(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) OutboundCreationResult.prototype[Symbol.dispose] = OutboundCreationResult.prototype.free;
var OwnUserIdentity = class _OwnUserIdentity {
  static __wrap(ptr) {
    const obj = Object.create(_OwnUserIdentity.prototype);
    obj.__wbg_ptr = ptr;
    OwnUserIdentityFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    OwnUserIdentityFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_ownuseridentity_free(ptr, 0);
  }
  /**
   * Was this identity verified since initial observation and is not anymore?
   *
   * Such a violation should be reported to the local user by the
   * application, and resolved by
   *
   * - Verifying the new identity with {@link requestVerification}, or:
   * - Withdrawing the verification requirement with {@link
   *   withdrawVerification}.
   * @returns {boolean}
   */
  hasVerificationViolation() {
    const ret = wasm.ownuseridentity_hasVerificationViolation(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this user identity verified?
   * @returns {boolean}
   */
  isVerified() {
    const ret = wasm.ownuseridentity_isVerified(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get the master key of the identity.
   * @returns {string}
   */
  get masterKey() {
    let deferred2_0;
    let deferred2_1;
    try {
      const ret = wasm.ownuseridentity_masterKey(this.__wbg_ptr);
      var ptr1 = ret[0];
      var len1 = ret[1];
      if (ret[3]) {
        ptr1 = 0;
        len1 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred2_0 = ptr1;
      deferred2_1 = len1;
      return getStringFromWasm0(ptr1, len1);
    } finally {
      wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
    }
  }
  /**
   * Send a verification request to our other devices.
   * @param {VerificationMethod[]} [methods]
   * @returns {Promise<[VerificationRequest, OutgoingVerificationRequest]>}
   */
  requestVerification(methods) {
    let ptr0 = 0, len0 = 0;
    try {
      if (!isLikeNone(methods)) {
        len0 = methods.length;
        ptr0 = wasm.__wbindgen_malloc(len0 * 8, 8) >>> 0;
        const view0 = getDataViewMemory0();
        for (let j0 = 0; j0 < len0; j0++) {
          const e0 = methods[j0];
          const p0 = ptr0 + j0 * 8;
          view0.setFloat64(p0 + 0, e0, true);
        }
      }
    } catch (e) {
      if (ptr0) wasm.__wbindgen_free(ptr0, len0 * 8, 8);
      throw e;
    }
    const ret = wasm.ownuseridentity_requestVerification(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Get the self-signing key of the identity.
   * @returns {string}
   */
  get selfSigningKey() {
    let deferred2_0;
    let deferred2_1;
    try {
      const ret = wasm.ownuseridentity_selfSigningKey(this.__wbg_ptr);
      var ptr1 = ret[0];
      var len1 = ret[1];
      if (ret[3]) {
        ptr1 = 0;
        len1 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred2_0 = ptr1;
      deferred2_1 = len1;
      return getStringFromWasm0(ptr1, len1);
    } finally {
      wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
    }
  }
  /**
   * Does our user identity trust our own device, i.e. have we signed our own
   * device keys with our self-signing key?
   * @returns {Promise<boolean>}
   */
  trustsOurOwnDevice() {
    const ret = wasm.ownuseridentity_trustsOurOwnDevice(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the user-signing key of the identity. This is only present for our
   * own user identity.
   * @returns {string}
   */
  get userSigningKey() {
    let deferred2_0;
    let deferred2_1;
    try {
      const ret = wasm.ownuseridentity_userSigningKey(this.__wbg_ptr);
      var ptr1 = ret[0];
      var len1 = ret[1];
      if (ret[3]) {
        ptr1 = 0;
        len1 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred2_0 = ptr1;
      deferred2_1 = len1;
      return getStringFromWasm0(ptr1, len1);
    } finally {
      wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
    }
  }
  /**
   * Mark our user identity as verified.
   *
   * This will mark the identity locally as verified and sign it with our own
   * device.
   *
   * Returns a signature upload request that needs to be sent out.
   * @returns {Promise<SignatureUploadRequest>}
   */
  verify() {
    const ret = wasm.ownuseridentity_verify(this.__wbg_ptr);
    return ret;
  }
  /**
   * True if we verified our own identity at some point in the past.
   *
   * To reset this latch back to `false`, call {@link withdrawVerification}.
   * @returns {boolean}
   */
  wasPreviouslyVerified() {
    const ret = wasm.ownuseridentity_wasPreviouslyVerified(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Remove the requirement for this identity to be verified.
   *
   * If an identity was previously verified and is not any longer, it will be
   * reported to the user. In order to remove this notice users have to
   * verify again or to withdraw the verification requirement.
   * @returns {Promise<void>}
   */
  withdrawVerification() {
    const ret = wasm.ownuseridentity_withdrawVerification(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) OwnUserIdentity.prototype[Symbol.dispose] = OwnUserIdentity.prototype.free;
var PickledInboundGroupSession = class _PickledInboundGroupSession {
  static __unwrap(jsValue) {
    if (!(jsValue instanceof _PickledInboundGroupSession)) {
      return 0;
    }
    return jsValue.__destroy_into_raw();
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    PickledInboundGroupSessionFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_pickledinboundgroupsession_free(ptr, 0);
  }
  /**
   * Flag remembering if the session has been backed up.
   * @returns {boolean}
   */
  get backedUp() {
    const ret = wasm.__wbg_get_pickledinboundgroupsession_backedUp(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Flag remembering if the session was directly sent to us by the sender
   * or if it was imported.
   * @returns {boolean}
   */
  get imported() {
    const ret = wasm.__wbg_get_pickledinboundgroupsession_imported(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * The pickle string holding the Megolm Session, as returned by
   * `olm_pickle_inbound_group_session` in libolm.
   * @returns {string}
   */
  get pickle() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_pickledinboundgroupsession_pickle(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The id of the room that the session is used in.
   *
   * Nullable so that a `PickledInboundGroupSession` can be constructed
   * incrementally. Must be populated!
   * @returns {RoomId | undefined}
   */
  get roomId() {
    const ret = wasm.__wbg_get_pickledinboundgroupsession_roomId(this.__wbg_ptr);
    return ret === 0 ? void 0 : RoomId.__wrap(ret);
  }
  /**
   * The public curve25519 key of the account that sent us the session.
   * @returns {string}
   */
  get senderKey() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_pickledinboundgroupsession_senderKey(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The public ed25519 key of the account that is believed to have initiated
   * the session, if known.
   *
   * If the session was received directly from the creator via an
   * Olm-encrypted `m.room_key` event, this value is taken from the `keys`
   * property of the plaintext payload of that event (see
   * [`m.olm.v1.curve25519-aes-sha2`]).
   *
   * If the session was forwarded to us using an [`m.forwarded_room_key`],
   * this value is a copy of the `sender_claimed_ed25519_key` from the
   * content of the event.
   *
   * [`m.olm.v1.curve25519-aes-sha2`]: https://spec.matrix.org/v1.9/client-server-api/#molmv1curve25519-aes-sha2
   * [`m.forwarded_room_key`]: https://spec.matrix.org/v1.9/client-server-api/#mforwarded_room_key
   * @returns {string | undefined}
   */
  get senderSigningKey() {
    const ret = wasm.__wbg_get_pickledinboundgroupsession_senderSigningKey(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Construct a new `PickledInboundGroupSession`, with default values.
   */
  constructor() {
    const ret = wasm.pickledinboundgroupsession_new();
    this.__wbg_ptr = ret;
    PickledInboundGroupSessionFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Flag remembering if the session has been backed up.
   * @param {boolean} arg0
   */
  set backedUp(arg0) {
    wasm.__wbg_set_pickledinboundgroupsession_backedUp(this.__wbg_ptr, arg0);
  }
  /**
   * Flag remembering if the session was directly sent to us by the sender
   * or if it was imported.
   * @param {boolean} arg0
   */
  set imported(arg0) {
    wasm.__wbg_set_pickledinboundgroupsession_imported(this.__wbg_ptr, arg0);
  }
  /**
   * The pickle string holding the Megolm Session, as returned by
   * `olm_pickle_inbound_group_session` in libolm.
   * @param {string} arg0
   */
  set pickle(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_pickledinboundgroupsession_pickle(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The id of the room that the session is used in.
   *
   * Nullable so that a `PickledInboundGroupSession` can be constructed
   * incrementally. Must be populated!
   * @param {RoomId | null} [arg0]
   */
  set roomId(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, RoomId);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_pickledinboundgroupsession_roomId(this.__wbg_ptr, ptr0);
  }
  /**
   * The public curve25519 key of the account that sent us the session.
   * @param {string} arg0
   */
  set senderKey(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_pickledinboundgroupsession_senderKey(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The public ed25519 key of the account that is believed to have initiated
   * the session, if known.
   *
   * If the session was received directly from the creator via an
   * Olm-encrypted `m.room_key` event, this value is taken from the `keys`
   * property of the plaintext payload of that event (see
   * [`m.olm.v1.curve25519-aes-sha2`]).
   *
   * If the session was forwarded to us using an [`m.forwarded_room_key`],
   * this value is a copy of the `sender_claimed_ed25519_key` from the
   * content of the event.
   *
   * [`m.olm.v1.curve25519-aes-sha2`]: https://spec.matrix.org/v1.9/client-server-api/#molmv1curve25519-aes-sha2
   * [`m.forwarded_room_key`]: https://spec.matrix.org/v1.9/client-server-api/#mforwarded_room_key
   * @param {string | null} [arg0]
   */
  set senderSigningKey(arg0) {
    var ptr0 = isLikeNone(arg0) ? 0 : passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    var len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_pickledinboundgroupsession_senderSigningKey(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) PickledInboundGroupSession.prototype[Symbol.dispose] = PickledInboundGroupSession.prototype.free;
var PickledSession = class _PickledSession {
  static __unwrap(jsValue) {
    if (!(jsValue instanceof _PickledSession)) {
      return 0;
    }
    return jsValue.__destroy_into_raw();
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    PickledSessionFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_pickledsession_free(ptr, 0);
  }
  /**
   * Was the session created using a fallback key?
   * @returns {boolean}
   */
  get createdUsingFallbackKey() {
    const ret = wasm.__wbg_get_pickledsession_createdUsingFallbackKey(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * When the session was created.
   * @returns {Date}
   */
  get creationTime() {
    const ret = wasm.__wbg_get_pickledsession_creationTime(this.__wbg_ptr);
    return ret;
  }
  /**
   * When the session was last used.
   * @returns {Date}
   */
  get lastUseTime() {
    const ret = wasm.__wbg_get_pickledsession_lastUseTime(this.__wbg_ptr);
    return ret;
  }
  /**
   * The pickle string holding the Olm Session, as returned by
   * `olm_pickle_session` in libolm.
   * @returns {string}
   */
  get pickle() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_pickledsession_pickle(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The base64-encoded public curve25519 key of the other user that we share
   * this session with.
   * @returns {string}
   */
  get senderKey() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_pickledsession_senderKey(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Construct a new `PickledSession`, with default values.
   */
  constructor() {
    const ret = wasm.pickledsession_new();
    this.__wbg_ptr = ret;
    PickledSessionFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Was the session created using a fallback key?
   * @param {boolean} arg0
   */
  set createdUsingFallbackKey(arg0) {
    wasm.__wbg_set_pickledsession_createdUsingFallbackKey(this.__wbg_ptr, arg0);
  }
  /**
   * When the session was created.
   * @param {Date} arg0
   */
  set creationTime(arg0) {
    wasm.__wbg_set_pickledsession_creationTime(this.__wbg_ptr, arg0);
  }
  /**
   * When the session was last used.
   * @param {Date} arg0
   */
  set lastUseTime(arg0) {
    wasm.__wbg_set_pickledsession_lastUseTime(this.__wbg_ptr, arg0);
  }
  /**
   * The pickle string holding the Olm Session, as returned by
   * `olm_pickle_session` in libolm.
   * @param {string} arg0
   */
  set pickle(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_pickledsession_pickle(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The base64-encoded public curve25519 key of the other user that we share
   * this session with.
   * @param {string} arg0
   */
  set senderKey(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_pickledsession_senderKey(this.__wbg_ptr, ptr0, len0);
  }
};
if (Symbol.dispose) PickledSession.prototype[Symbol.dispose] = PickledSession.prototype.free;
var PkDecryption = class _PkDecryption {
  static __wrap(ptr) {
    const obj = Object.create(_PkDecryption.prototype);
    obj.__wbg_ptr = ptr;
    PkDecryptionFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    PkDecryptionFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_pkdecryption_free(ptr, 0);
  }
  /**
   * Decrypts an encrypted message and returns the plaintext as a UTF-8
   * string.
   * @param {PkMessage} message
   * @returns {string}
   */
  decryptString(message) {
    let deferred2_0;
    let deferred2_1;
    try {
      _assertClass(message, PkMessage);
      const ret = wasm.pkdecryption_decryptString(this.__wbg_ptr, message.__wbg_ptr);
      var ptr1 = ret[0];
      var len1 = ret[1];
      if (ret[3]) {
        ptr1 = 0;
        len1 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred2_0 = ptr1;
      deferred2_1 = len1;
      return getStringFromWasm0(ptr1, len1);
    } finally {
      wasm.__wbindgen_free(deferred2_0, deferred2_1, 1);
    }
  }
  /**
   * Decrypts an encrypted message and returns the raw `Uint8Array`.
   * @param {PkMessage} message
   * @returns {Uint8Array}
   */
  decrypt(message) {
    _assertClass(message, PkMessage);
    const ret = wasm.pkdecryption_decrypt(this.__wbg_ptr, message.__wbg_ptr);
    if (ret[3]) {
      throw takeFromExternrefTable0(ret[2]);
    }
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
  /**
   * Creates a `PkDecryption` instance from a secret key.
   * @param {Curve25519SecretKey} key
   * @returns {PkDecryption}
   */
  static fromKey(key) {
    _assertClass(key, Curve25519SecretKey);
    const ret = wasm.pkdecryption_fromKey(key.__wbg_ptr);
    return _PkDecryption.__wrap(ret);
  }
  /**
   * Creates a new `PkDecryption` instance with a newly generated key pair.
   */
  constructor() {
    const ret = wasm.pkdecryption_new();
    this.__wbg_ptr = ret;
    PkDecryptionFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Returns the public key associated with this decryption instance.
   *
   * This can be used to construct a {@link PkEncryption} object to encrypt a
   * message for this `PkDecryption` object.
   * @returns {Curve25519PublicKey}
   */
  publicKey() {
    const ret = wasm.pkdecryption_publicKey(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
  /**
   * Returns the secret key associated with this `PkDecryption` instance.
   * @returns {Curve25519SecretKey}
   */
  secretKey() {
    const ret = wasm.pkdecryption_secretKey(this.__wbg_ptr);
    return Curve25519SecretKey.__wrap(ret);
  }
};
if (Symbol.dispose) PkDecryption.prototype[Symbol.dispose] = PkDecryption.prototype.free;
var PkEncryption = class _PkEncryption {
  static __wrap(ptr) {
    const obj = Object.create(_PkEncryption.prototype);
    obj.__wbg_ptr = ptr;
    PkEncryptionFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    PkEncryptionFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_pkencryption_free(ptr, 0);
  }
  /**
   * Encrypts a string message and returns an encrypted {@link PkMessage}.
   * @param {string} message
   * @returns {PkMessage}
   */
  encryptString(message) {
    const ptr0 = passStringToWasm0(message, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.pkencryption_encryptString(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return PkMessage.__wrap(ret[0]);
  }
  /**
   * Encrypts a byte message and returns an encrypted {@link PkMessage}.
   * @param {Uint8Array | number[]} message
   * @returns {PkMessage}
   */
  encrypt(message) {
    const ptr0 = passArray8ToWasm0(message, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.pkencryption_encrypt(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return PkMessage.__wrap(ret[0]);
  }
  /**
   * Creates a new `PkEncryption` instance from a public key.
   * @param {Curve25519PublicKey} public_key
   * @returns {PkEncryption}
   */
  static fromKey(public_key) {
    _assertClass(public_key, Curve25519PublicKey);
    const ret = wasm.pkencryption_fromKey(public_key.__wbg_ptr);
    return _PkEncryption.__wrap(ret);
  }
};
if (Symbol.dispose) PkEncryption.prototype[Symbol.dispose] = PkEncryption.prototype.free;
var PkMessage = class _PkMessage {
  static __wrap(ptr) {
    const obj = Object.create(_PkMessage.prototype);
    obj.__wbg_ptr = ptr;
    PkMessageFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    PkMessageFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_pkmessage_free(ptr, 0);
  }
  /**
   * Returns the raw ciphertext as a `Uint8Array`.
   * @returns {Uint8Array}
   */
  ciphertext() {
    const ret = wasm.pkmessage_ciphertext(this.__wbg_ptr);
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
  /**
   * Returns the ephemeral public key used during encryption.
   * @returns {Curve25519PublicKey}
   */
  ephemeralKey() {
    const ret = wasm.pkmessage_ephemeralKey(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
  /**
   * Constructs a `PkMessage` from a base64-encoded representation.
   * @param {Base64EncodedPkMessage} message
   * @returns {PkMessage}
   */
  static fromBase64(message) {
    _assertClass(message, Base64EncodedPkMessage);
    const ret = wasm.pkmessage_fromBase64(message.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _PkMessage.__wrap(ret[0]);
  }
  /**
   * Constructs a `PkMessage` from its parts: ciphertext, MAC, and ephemeral
   * key.
   * @param {Uint8Array | number[]} ciphertext
   * @param {Uint8Array | number[]} mac
   * @param {Curve25519PublicKey} ephemeral_key
   * @returns {PkMessage}
   */
  static fromParts(ciphertext, mac, ephemeral_key) {
    _assertClass(ephemeral_key, Curve25519PublicKey);
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passArray8ToWasm0(ciphertext, wasm.__wbindgen_malloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passArray8ToWasm0(mac, wasm.__wbindgen_malloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.pkmessage_fromParts(ptr0, len0, ptr1, len1, ephemeral_key.__wbg_ptr);
    return _PkMessage.__wrap(ret);
  }
  /**
   * Returns the raw message authentication code (MAC) as a `Uint8Array`.
   * @returns {Uint8Array}
   */
  mac() {
    const ret = wasm.pkmessage_mac(this.__wbg_ptr);
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
  /**
   * Converts the `PkMessage` into a base64-encoded representation.
   * @returns {Base64EncodedPkMessage}
   */
  toBase64() {
    const ret = wasm.pkmessage_toBase64(this.__wbg_ptr);
    return Base64EncodedPkMessage.__wrap(ret);
  }
};
if (Symbol.dispose) PkMessage.prototype[Symbol.dispose] = PkMessage.prototype.free;
var PlainTextToDeviceEvent = class _PlainTextToDeviceEvent {
  static __wrap(ptr) {
    const obj = Object.create(_PlainTextToDeviceEvent.prototype);
    obj.__wbg_ptr = ptr;
    PlainTextToDeviceEventFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    PlainTextToDeviceEventFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_plaintexttodeviceevent_free(ptr, 0);
  }
  /**
   * The to-device message, containing `type`, `sender` and `content` fields,
   * encoded as JSON.
   * @returns {string}
   */
  get rawEvent() {
    const ret = wasm.__wbg_get_plaintexttodeviceevent_rawEvent(this.__wbg_ptr);
    return ret;
  }
  /**
   * The type of processed to-device event. Always {@link
   * ProcessedToDeviceEventType.PlainText} for this type.
   * @returns {ProcessedToDeviceEventType}
   */
  get type() {
    const ret = wasm.plaintexttodeviceevent_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) PlainTextToDeviceEvent.prototype[Symbol.dispose] = PlainTextToDeviceEvent.prototype.free;
var ProcessedToDeviceEventType = Object.freeze({
  /**
   * A successfully-decrypted encrypted to-device message.
   */
  Decrypted: 0,
  "0": "Decrypted",
  /**
   * An encrypted to-device message which could not be decrypted.
   */
  UnableToDecrypt: 1,
  "1": "UnableToDecrypt",
  /**
   * An unencrypted to-device message (sent in clear).
   */
  PlainText: 2,
  "2": "PlainText",
  /**
   * An invalid to-device message that was ignored because it is missing some
   * required information to be processed (like no event `type` for
   * example)
   */
  Invalid: 3,
  "3": "Invalid"
});
var PutDehydratedDeviceRequest = class _PutDehydratedDeviceRequest {
  static __wrap(ptr) {
    const obj = Object.create(_PutDehydratedDeviceRequest.prototype);
    obj.__wbg_ptr = ptr;
    PutDehydratedDeviceRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    PutDehydratedDeviceRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_putdehydrateddevicerequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the rest of the payload: `rooms`.
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_putdehydrateddevicerequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `PutDehydratedDeviceRequest`
   * @param {string} body
   */
  constructor(body) {
    const ret = wasm.putdehydrateddevicerequest_new(body);
    this.__wbg_ptr = ret;
    PutDehydratedDeviceRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
};
if (Symbol.dispose) PutDehydratedDeviceRequest.prototype[Symbol.dispose] = PutDehydratedDeviceRequest.prototype.free;
var Qr = class _Qr {
  static __wrap(ptr) {
    const obj = Object.create(_Qr.prototype);
    obj.__wbg_ptr = ptr;
    QrFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    QrFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_qr_free(ptr, 0);
  }
  /**
   * Get info about the cancellation if the verification flow has
   * been cancelled.
   * @returns {CancelInfo | undefined}
   */
  cancelInfo() {
    const ret = wasm.qr_cancelInfo(this.__wbg_ptr);
    return ret === 0 ? void 0 : CancelInfo.__wrap(ret);
  }
  /**
   * Cancel the verification.
   *
   * This cancels the verification with given code (e.g. `m.user`).
   *
   * Returns either an `OutgoingVerificationRequest` which should be sent
   * out, or `undefined` if the verification is already cancelled.
   * @param {string} code
   * @returns {OutgoingVerificationRequest | undefined}
   */
  cancelWithCode(code) {
    const ptr0 = passStringToWasm0(code, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.qr_cancelWithCode(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Cancel the verification flow.
   *
   * Returns either an `OutgoingVerificationRequest` which should be sent
   * out, or `undefined` if the verification is already cancelled.
   * @returns {OutgoingVerificationRequest | undefined}
   */
  cancel() {
    const ret = wasm.qr_cancel(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Confirm that the other side has scanned our QR code.
   *
   * Returns either an `OutgoingVerificationRequest` which should be sent
   * out, or `undefined` if the verification is already confirmed.
   * @returns {OutgoingVerificationRequest | undefined}
   */
  confirmScanning() {
    const ret = wasm.qr_confirmScanning(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Get the unique ID that identifies this QR verification flow,
   * be either a to-device request ID or a room event ID.
   * @returns {string}
   */
  get flowId() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.qr_flowId(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Has the scanning of the QR code been confirmed by us?
   * @returns {boolean}
   */
  hasBeenConfirmed() {
    const ret = wasm.qr_hasBeenConfirmed(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Has the QR verification been scanned by the other side.
   *
   * When the verification object is in this state it’s required
   * that the user confirms that the other side has scanned the QR
   * code.
   * @returns {boolean}
   */
  hasBeenScanned() {
    const ret = wasm.qr_hasBeenScanned(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Has the verification flow been cancelled?
   * @returns {boolean}
   */
  isCancelled() {
    const ret = wasm.qr_isCancelled(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Has the verification flow completed?
   * @returns {boolean}
   */
  isDone() {
    const ret = wasm.qr_isDone(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this a verification that is verifying one of our own devices?
   * @returns {boolean}
   */
  isSelfVerification() {
    const ret = wasm.qr_isSelfVerification(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get the device ID of the other side.
   * @returns {DeviceId}
   */
  get otherDeviceId() {
    const ret = wasm.qr_otherDeviceId(this.__wbg_ptr);
    return DeviceId.__wrap(ret);
  }
  /**
   * Get the user id of the other user that is participating in
   * this verification flow.
   * @returns {UserId}
   */
  get otherUserId() {
    const ret = wasm.qr_otherUserId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * Notify the other side that we have successfully scanned the QR
   * code and that the QR verification flow can start.
   *
   * This will return some OutgoingContent if the object is in the
   * correct state to start the verification flow, otherwise None.
   * @returns {OutgoingVerificationRequest | undefined}
   */
  reciprocate() {
    const ret = wasm.qr_reciprocate(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Have we successfully scanned the QR code and are able to send
   * a reciprocation event?
   * @returns {boolean}
   */
  reciprocated() {
    const ret = wasm.qr_reciprocated(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Register a callback which will be called whenever there is an update to
   * the request
   *
   * The `callback` is called with no parameters.
   * @param {() => Promise<void>} callback
   */
  registerChangesCallback(callback) {
    wasm.qr_registerChangesCallback(this.__wbg_ptr, callback);
  }
  /**
   * Get the room id if the verification is happening inside a
   * room.
   * @returns {RoomId | undefined}
   */
  get roomId() {
    const ret = wasm.qr_roomId(this.__wbg_ptr);
    return ret === 0 ? void 0 : RoomId.__wrap(ret);
  }
  /**
   * Get the current state of this request.
   *
   * Returns a `QrState`.
   * @returns {QrState}
   */
  state() {
    const ret = wasm.qr_state(this.__wbg_ptr);
    return ret;
  }
  /**
   * Generate a the raw bytes that should be encoded as a QR code
   * is representing this verification flow.
   *
   * The `to_qr_code` method can be used to instead output a QrCode
   * object that can be rendered.
   * @returns {Uint8ClampedArray}
   */
  toBytes() {
    const ret = wasm.qr_toBytes(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Generate a QR code object that is representing this
   * verification flow.
   *
   * The QrCode can then be rendered as an image or as an unicode
   * string.
   *
   * The `to_bytes` method can be used to instead output the raw
   * bytes that should be encoded as a QR code.
   *
   * Returns a `QrCode`.
   * @returns {QrCode}
   */
  toQrCode() {
    const ret = wasm.qr_toQrCode(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return QrCode.__wrap(ret[0]);
  }
  /**
   * Get our own user ID.
   * @returns {UserId}
   */
  get userId() {
    const ret = wasm.qr_userId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * Did we initiate the verification request?
   * @returns {boolean}
   */
  weStarted() {
    const ret = wasm.qr_weStarted(this.__wbg_ptr);
    return ret !== 0;
  }
};
if (Symbol.dispose) Qr.prototype[Symbol.dispose] = Qr.prototype.free;
var QrCode = class _QrCode {
  static __wrap(ptr) {
    const obj = Object.create(_QrCode.prototype);
    obj.__wbg_ptr = ptr;
    QrCodeFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    QrCodeFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_qrcode_free(ptr, 0);
  }
  /**
   * Render the QR code into a `Uint8ClampedArray` where 1 represents a
   * dark pixel and 0 a white pixel.
   * @returns {Uint8ClampedArray}
   */
  renderIntoBuffer() {
    const ret = wasm.qrcode_renderIntoBuffer(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
};
if (Symbol.dispose) QrCode.prototype[Symbol.dispose] = QrCode.prototype.free;
var QrCodeData = class _QrCodeData {
  static __wrap(ptr) {
    const obj = Object.create(_QrCodeData.prototype);
    obj.__wbg_ptr = ptr;
    QrCodeDataFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    QrCodeDataFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_qrcodedata_free(ptr, 0);
  }
  /**
   * Attempt to decode a base64 encoded string into a {@link QrCodeData}
   * object.
   * @param {string} data
   * @returns {QrCodeData}
   */
  static fromBase64(data) {
    const ptr0 = passStringToWasm0(data, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.qrcodedata_fromBase64(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _QrCodeData.__wrap(ret[0]);
  }
  /**
   * Attempt to decode a slice of bytes into a {@link QrCodeData} object.
   *
   * The slice of bytes would generally be returned by a QR code decoder.
   * @param {Uint8Array | number[]} bytes
   * @returns {QrCodeData}
   */
  static fromBytes(bytes) {
    const ptr0 = passArray8ToWasm0(bytes, wasm.__wbindgen_malloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.qrcodedata_fromBytes(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _QrCodeData.__wrap(ret[0]);
  }
  /**
   * Get the intent-specific data embedded in the {@link QrCodeData}.
   * @returns {QrCodeIntentData}
   */
  get intentData() {
    const ret = wasm.qrcodedata_intentData(this.__wbg_ptr);
    return QrCodeIntentData.__wrap(ret);
  }
  /**
   * Get the mode of this {@link QrCodeData} instance.
   * @returns {QrCodeIntent}
   */
  get mode() {
    const ret = wasm.qrcodedata_mode(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create new {@link QrCodeData} from a given public key, a rendezvous ID
   * and, a base homeserver URL.
   *
   * This creates a QR code which conforms to
   * {@link https://github.com/matrix-org/matrix-spec-proposals/pull/4388 MSC4388} of the data
   * format for QR login.
   * @param {Curve25519PublicKey} public_key
   * @param {string} rendezvous_id
   * @param {string} base_url
   * @param {QrCodeIntent} intent
   * @returns {QrCodeData}
   */
  static newMsc4388(public_key, rendezvous_id, base_url, intent) {
    const val4 = +intent;
    let ptr0, ptr1, len1, ptr2, len2;
    try {
      _assertClass(public_key, Curve25519PublicKey);
      ptr0 = public_key.__destroy_into_raw();
      ptr1 = passStringToWasm0(rendezvous_id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      ptr2 = passStringToWasm0(base_url, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len2 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr2) {
        wasm.__wbindgen_free(ptr2, len2 * 1, 1);
      }
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) wasm.__wbg_curve25519publickey_free(ptr0, 1);
      throw e;
    }
    const ret = wasm.qrcodedata_newMsc4388(ptr0, ptr1, len1, ptr2, len2, val4);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _QrCodeData.__wrap(ret[0]);
  }
  /**
   * Create new {@link QrCodeData} from a given public key, a rendezvous URL
   * and, optionally, a server name for the homeserver.
   *
   * If a server name is given, then the {@link QrCodeData} mode will be
   * {@link QrCodeIntent.Reciprocate}, i.e. the QR code will contain data for
   * the existing device to display the QR code.
   *
   * If no server name is given, the {@link QrCodeData} mode will be
   * {@link QrCodeIntent.Login}, i.e. the QR code will contain data for the
   * new device to display the QR code.
   * @param {Curve25519PublicKey} public_key
   * @param {string} rendezvous_url
   * @param {string | null} [server_name]
   */
  constructor(public_key, rendezvous_url, server_name) {
    let ptr0, ptr1, len1, ptr2, len2;
    try {
      _assertClass(public_key, Curve25519PublicKey);
      ptr0 = public_key.__destroy_into_raw();
      ptr1 = passStringToWasm0(rendezvous_url, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
      ptr2 = isLikeNone(server_name) ? 0 : passStringToWasm0(server_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len2 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr2) {
        wasm.__wbindgen_free(ptr2, len2 * 1, 1);
      }
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) wasm.__wbg_curve25519publickey_free(ptr0, 1);
      throw e;
    }
    const ret = wasm.qrcodedata_new(ptr0, ptr1, len1, ptr2, len2);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    QrCodeDataFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get the Curve25519 public key embedded in the {@link QrCodeData}.
   *
   * This Curve25519 public key should be used to establish an
   * [HPKE](https://www.rfc-editor.org/rfc/rfc9180.html)
   * (Hybrid Public Key Encryption) channel with the other device.
   * @returns {Curve25519PublicKey}
   */
  get publicKey() {
    const ret = wasm.qrcodedata_publicKey(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
  /**
   * Get the URL of the rendezvous server which will be used to exchange
   * messages between the two devices.
   * @returns {string | undefined}
   */
  get rendezvousUrl() {
    const ret = wasm.qrcodedata_rendezvousUrl(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Get the server name of the homeserver which the new device will be
   * logged in to.
   *
   * This will be only available if the existing device has generated the QR
   * code and the new device is the one scanning the QR code.
   * @returns {string | undefined}
   */
  get serverName() {
    const ret = wasm.qrcodedata_serverName(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Encode the {@link QrCodeData} into a string using base64.
   *
   * This format can be used for debugging purposes and the
   * [`QrcodeData::from_base64()`] method can be used to parse the string
   * again.
   * @returns {string}
   */
  toBase64() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.qrcodedata_toBase64(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Encode the {@link QrCodeData} into a list of bytes.
   *
   * The list of bytes can be used by a QR code generator to create an image
   * containing a QR code.
   * @returns {Uint8Array}
   */
  toBytes() {
    const ret = wasm.qrcodedata_toBytes(this.__wbg_ptr);
    var v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
    wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    return v1;
  }
};
if (Symbol.dispose) QrCodeData.prototype[Symbol.dispose] = QrCodeData.prototype.free;
var QrCodeIntent = Object.freeze({
  /**
   * The new device is displaying the QR code.
   */
  Login: 0,
  "0": "Login",
  /**
   * The existing device is displaying the QR code.
   */
  Reciprocate: 1,
  "1": "Reciprocate"
});
var QrCodeIntentData = class _QrCodeIntentData {
  static __wrap(ptr) {
    const obj = Object.create(_QrCodeIntentData.prototype);
    obj.__wbg_ptr = ptr;
    QrCodeIntentDataFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    QrCodeIntentDataFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_qrcodeintentdata_free(ptr, 0);
  }
  /**
   * The MSC4108-specific intent data.
   *
   * This will not be `null` only if the {@link QrCodeData} contains data as
   * specified in the QR code format of MSC4108. Otherwise it will contain
   * MSC4388-specific intent data.
   * @returns {Msc4108IntentData | undefined}
   */
  get msc4108() {
    const ret = wasm.__wbg_get_qrcodeintentdata_msc4108(this.__wbg_ptr);
    return ret === 0 ? void 0 : Msc4108IntentData.__wrap(ret);
  }
  /**
   * The MSC4833-specific intent data.
   *
   * This will not be `null` only if the {@link QrCodeData} contains data as
   * specified in the QR code format of MSC4388. Otherwise it will contain
   * MSC4108-specific intent data.
   * @returns {Msc4388IntentData | undefined}
   */
  get msc4388() {
    const ret = wasm.__wbg_get_qrcodeintentdata_msc4388(this.__wbg_ptr);
    return ret === 0 ? void 0 : Msc4388IntentData.__wrap(ret);
  }
  /**
   * The MSC4108-specific intent data.
   *
   * This will not be `null` only if the {@link QrCodeData} contains data as
   * specified in the QR code format of MSC4108. Otherwise it will contain
   * MSC4388-specific intent data.
   * @param {Msc4108IntentData | null} [arg0]
   */
  set msc4108(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, Msc4108IntentData);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_qrcodeintentdata_msc4108(this.__wbg_ptr, ptr0);
  }
  /**
   * The MSC4833-specific intent data.
   *
   * This will not be `null` only if the {@link QrCodeData} contains data as
   * specified in the QR code format of MSC4388. Otherwise it will contain
   * MSC4108-specific intent data.
   * @param {Msc4388IntentData | null} [arg0]
   */
  set msc4388(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, Msc4388IntentData);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_qrcodeintentdata_msc4388(this.__wbg_ptr, ptr0);
  }
};
if (Symbol.dispose) QrCodeIntentData.prototype[Symbol.dispose] = QrCodeIntentData.prototype.free;
var QrCodeScan = class _QrCodeScan {
  static __wrap(ptr) {
    const obj = Object.create(_QrCodeScan.prototype);
    obj.__wbg_ptr = ptr;
    QrCodeScanFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    QrCodeScanFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_qrcodescan_free(ptr, 0);
  }
  /**
   * Parse the decoded payload of a QR code in byte slice form.
   *
   * This method is useful if you would like to do your own custom QR code
   * decoding.
   * @param {Uint8ClampedArray} buffer
   * @returns {QrCodeScan}
   */
  static fromBytes(buffer) {
    const ret = wasm.qrcodescan_fromBytes(buffer);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _QrCodeScan.__wrap(ret[0]);
  }
};
if (Symbol.dispose) QrCodeScan.prototype[Symbol.dispose] = QrCodeScan.prototype.free;
var QrState = Object.freeze({
  /**
   * We have received the other device's details (from the
   * `m.key.verification.request` or `m.key.verification.ready`) and
   * established the shared secret, so can
   * display the QR code.
   */
  Created: 0,
  "0": "Created",
  /**
   * The other side has scanned our QR code and sent an
   * `m.key.verification.start` message with `method: m.reciprocate.v1` with
   * matching shared secret.
   */
  Scanned: 1,
  "1": "Scanned",
  /**
   * Our user has confirmed that the other device scanned successfully. We
   * have sent an `m.key.verification.done`.
   */
  Confirmed: 2,
  "2": "Confirmed",
  /**
   * We have scanned the other side's QR code and are able to send a
   * `m.key.verification.start` message with `method: m.reciprocate.v1`.
   *
   * Call `Qr::reciprocate` to build the start message.
   *
   * Note that, despite the name of this state, we have not necessarily
   * yet sent the `m.reciprocate.v1` message.
   */
  Reciprocated: 3,
  "3": "Reciprocated",
  /**
   * Verification complete: we have received an `m.key.verification.done`
   * from the other side.
   */
  Done: 4,
  "4": "Done",
  /**
   * Verification cancelled or failed.
   */
  Cancelled: 5,
  "5": "Cancelled"
});
var RehydratedDevice = class _RehydratedDevice {
  static __wrap(ptr) {
    const obj = Object.create(_RehydratedDevice.prototype);
    obj.__wbg_ptr = ptr;
    RehydratedDeviceFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RehydratedDeviceFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_rehydrateddevice_free(ptr, 0);
  }
  /**
   * Receive the to-device events that sent to the dehydrated device
   *
   * The rehydrated device will decrypt the events and pass the room keys
   * into the `OlmMachine`.
   *
   * # Arguments
   *
   * * `to_device_events` is a JSON-encoded result of the `events` array from
   *   `/dehydrated_device/{device_id}/events`.
   * * `decryption_settings`: Optionally, the settings to use when decrypting
   *   to-device events. If not set, to-device events will be decrypted with
   *   a {@link TrustRequirement} of `Untrusted`.
   *
   * Returns an array of `RoomKeyInfo`, indicating the room keys that were
   * received.
   * @param {string} to_device_events
   * @param {DecryptionSettings | null} [decryption_settings]
   * @returns {Promise<RoomKeyInfo[]>}
   */
  receiveEvents(to_device_events, decryption_settings) {
    let ptr0, len0, ptr1 = 0;
    try {
      ptr0 = passStringToWasm0(to_device_events, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      if (!isLikeNone(decryption_settings)) {
        _assertClass(decryption_settings, DecryptionSettings);
        ptr1 = decryption_settings.__destroy_into_raw();
      }
    } catch (e) {
      if (ptr1) wasm.__wbg_decryptionsettings_free(ptr1, 1);
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.rehydrateddevice_receiveEvents(this.__wbg_ptr, ptr0, len0, ptr1);
    return ret;
  }
};
if (Symbol.dispose) RehydratedDevice.prototype[Symbol.dispose] = RehydratedDevice.prototype.free;
var RequestType = Object.freeze({
  /**
   * Represents a `KeysUploadRequest`.
   */
  KeysUpload: 0,
  "0": "KeysUpload",
  /**
   * Represents a `KeysQueryRequest`.
   */
  KeysQuery: 1,
  "1": "KeysQuery",
  /**
   * Represents a `KeysClaimRequest`.
   */
  KeysClaim: 2,
  "2": "KeysClaim",
  /**
   * Represents a `ToDeviceRequest`.
   */
  ToDevice: 3,
  "3": "ToDevice",
  /**
   * Represents a `SignatureUploadRequest`.
   */
  SignatureUpload: 4,
  "4": "SignatureUpload",
  /**
   * Represents a `RoomMessageRequest`.
   */
  RoomMessage: 5,
  "5": "RoomMessage",
  /**
   * Represents a `KeysBackupRequest`.
   */
  KeysBackup: 6,
  "6": "KeysBackup"
});
var RoomId = class _RoomId {
  static __wrap(ptr) {
    const obj = Object.create(_RoomId.prototype);
    obj.__wbg_ptr = ptr;
    RoomIdFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  static __unwrap(jsValue) {
    if (!(jsValue instanceof _RoomId)) {
      return 0;
    }
    return jsValue.__destroy_into_raw();
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomIdFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roomid_free(ptr, 0);
  }
  /**
   * Parse/validate and create a new `RoomId`.
   * @param {string} id
   */
  constructor(id) {
    const ptr0 = passStringToWasm0(id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.roomid_new(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    RoomIdFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Return the room ID as a string.
   * @returns {string}
   */
  toString() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.roomid_toString(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) RoomId.prototype[Symbol.dispose] = RoomId.prototype.free;
var RoomKeyCounts = class _RoomKeyCounts {
  static __wrap(ptr) {
    const obj = Object.create(_RoomKeyCounts.prototype);
    obj.__wbg_ptr = ptr;
    RoomKeyCountsFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomKeyCountsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roomkeycounts_free(ptr, 0);
  }
  /**
   * The number of backed up room keys.
   * @returns {number}
   */
  get backedUp() {
    const ret = wasm.__wbg_get_roomkeycounts_backedUp(this.__wbg_ptr);
    return ret;
  }
  /**
   * The total number of room keys.
   * @returns {number}
   */
  get total() {
    const ret = wasm.__wbg_get_roomkeycounts_total(this.__wbg_ptr);
    return ret;
  }
  /**
   * The number of backed up room keys.
   * @param {number} arg0
   */
  set backedUp(arg0) {
    wasm.__wbg_set_roomkeycounts_backedUp(this.__wbg_ptr, arg0);
  }
  /**
   * The total number of room keys.
   * @param {number} arg0
   */
  set total(arg0) {
    wasm.__wbg_set_roomkeycounts_total(this.__wbg_ptr, arg0);
  }
};
if (Symbol.dispose) RoomKeyCounts.prototype[Symbol.dispose] = RoomKeyCounts.prototype.free;
var RoomKeyImportResult = class _RoomKeyImportResult {
  static __wrap(ptr) {
    const obj = Object.create(_RoomKeyImportResult.prototype);
    obj.__wbg_ptr = ptr;
    RoomKeyImportResultFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomKeyImportResultFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roomkeyimportresult_free(ptr, 0);
  }
  /**
   * The number of room keys that were imported.
   * @returns {number}
   */
  get importedCount() {
    const ret = wasm.__wbg_get_roomkeyimportresult_importedCount(this.__wbg_ptr);
    return ret >>> 0;
  }
  /**
   * The total number of room keys that were found in the export.
   * @returns {number}
   */
  get totalCount() {
    const ret = wasm.__wbg_get_roomkeyimportresult_totalCount(this.__wbg_ptr);
    return ret >>> 0;
  }
  /**
   * The keys that were imported.
   *
   * A Map from room id to a Map of the sender key to a Set of session ids.
   *
   * Typescript type: `Map<string, Map<string, Set<string>>`.
   * @returns {Map<string, Map<string, Set<string>>>}
   */
  keys() {
    const ret = wasm.roomkeyimportresult_keys(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) RoomKeyImportResult.prototype[Symbol.dispose] = RoomKeyImportResult.prototype.free;
var RoomKeyInfo = class _RoomKeyInfo {
  static __wrap(ptr) {
    const obj = Object.create(_RoomKeyInfo.prototype);
    obj.__wbg_ptr = ptr;
    RoomKeyInfoFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomKeyInfoFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roomkeyinfo_free(ptr, 0);
  }
  /**
   * The {@link EncryptionAlgorithm} that this key is used for. Will be one
   * of the `m.megolm.*` algorithms.
   * @returns {EncryptionAlgorithm}
   */
  get algorithm() {
    const ret = wasm.roomkeyinfo_algorithm(this.__wbg_ptr);
    return ret;
  }
  /**
   * The room where the key is used.
   * @returns {RoomId}
   */
  get roomId() {
    const ret = wasm.roomkeyinfo_roomId(this.__wbg_ptr);
    return RoomId.__wrap(ret);
  }
  /**
   * The Curve25519 key of the device which initiated the session originally.
   * @returns {Curve25519PublicKey}
   */
  get senderKey() {
    const ret = wasm.roomkeyinfo_senderKey(this.__wbg_ptr);
    return Curve25519PublicKey.__wrap(ret);
  }
  /**
   * The ID of the session that the key is for.
   * @returns {string}
   */
  get sessionId() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.roomkeyinfo_sessionId(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) RoomKeyInfo.prototype[Symbol.dispose] = RoomKeyInfo.prototype.free;
var RoomKeyWithheldInfo = class _RoomKeyWithheldInfo {
  static __wrap(ptr) {
    const obj = Object.create(_RoomKeyWithheldInfo.prototype);
    obj.__wbg_ptr = ptr;
    RoomKeyWithheldInfoFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomKeyWithheldInfoFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roomkeywithheldinfo_free(ptr, 0);
  }
  /**
   * The encryption algorithm of the session that is being withheld.
   *
   * This may be from an `m.room_key.withheld` event, or from a shared room
   * key bundle under MSC4268.
   * @returns {EncryptionAlgorithm}
   */
  get algorithm() {
    const ret = wasm.roomkeywithheldinfo_algorithm(this.__wbg_ptr);
    return ret;
  }
  /**
   * The room ID of the session that is being withheld.
   * @returns {RoomId}
   */
  get roomId() {
    const ret = wasm.roomkeywithheldinfo_roomId(this.__wbg_ptr);
    return RoomId.__wrap(ret);
  }
  /**
   * The User ID of the sender of the withheld information.
   *
   * This may be the sender of an `m.room_key.withheld` event, or the sender
   * of a shared room key bundle under MSC4268.
   * @returns {UserId}
   */
  get sender() {
    const ret = wasm.roomkeywithheldinfo_sender(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * The session ID of the session that is being withheld.
   * @returns {string}
   */
  get sessionId() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.roomkeywithheldinfo_sessionId(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The `code` indicating why the key was withheld, such as `m.unverified`.
   *
   * This may be from an `m.room_key.withheld` event (such as
   * `m.unverified`), or from a shared room key bundle under MSC4268.
   * @returns {string}
   */
  get withheldCode() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.roomkeywithheldinfo_withheldCode(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) RoomKeyWithheldInfo.prototype[Symbol.dispose] = RoomKeyWithheldInfo.prototype.free;
var RoomMessageRequest = class _RoomMessageRequest {
  static __wrap(ptr) {
    const obj = Object.create(_RoomMessageRequest.prototype);
    obj.__wbg_ptr = ptr;
    RoomMessageRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomMessageRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roommessagerequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the message's content.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_roommessagerequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * A string representing the type of event to be sent.
   * @returns {string}
   */
  get event_type() {
    const ret = wasm.__wbg_get_roommessagerequest_event_type(this.__wbg_ptr);
    return ret;
  }
  /**
   * The request ID.
   * @returns {string}
   */
  get id() {
    const ret = wasm.__wbg_get_roommessagerequest_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * A string representing the room to send the event to.
   * @returns {string}
   */
  get room_id() {
    const ret = wasm.__wbg_get_roommessagerequest_room_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * A string representing the transaction ID for this event.
   *
   * Clients should generate an ID unique across requests with the same
   * access token; it will be used by the server to ensure idempotency of
   * requests.
   * @returns {string}
   */
  get txn_id() {
    const ret = wasm.__wbg_get_roommessagerequest_txn_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `RoomMessageRequest`.
   * @param {string} id
   * @param {string} room_id
   * @param {string} txn_id
   * @param {string} event_type
   * @param {string} content
   */
  constructor(id, room_id, txn_id, event_type, content) {
    const ret = wasm.roommessagerequest_new(id, room_id, txn_id, event_type, content);
    this.__wbg_ptr = ret;
    RoomMessageRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get its request type.
   * @returns {RequestType}
   */
  get type() {
    const ret = wasm.roommessagerequest_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) RoomMessageRequest.prototype[Symbol.dispose] = RoomMessageRequest.prototype.free;
var RoomPendingKeyBundleDetails = class _RoomPendingKeyBundleDetails {
  static __wrap(ptr) {
    const obj = Object.create(_RoomPendingKeyBundleDetails.prototype);
    obj.__wbg_ptr = ptr;
    RoomPendingKeyBundleDetailsFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomPendingKeyBundleDetailsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roompendingkeybundledetails_free(ptr, 0);
  }
  /**
   * The time that the invite was accepted.
   * @returns {number}
   */
  get inviteAcceptedAtMillis() {
    const ret = wasm.roompendingkeybundledetails_inviteAcceptedAtMillis(this.__wbg_ptr);
    return ret;
  }
  /**
   * The ID of the user that invited us
   * @returns {UserId}
   */
  get inviterId() {
    const ret = wasm.roompendingkeybundledetails_inviterId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * The room that is waiting for a key bundle.
   * @returns {RoomId}
   */
  get roomId() {
    const ret = wasm.roompendingkeybundledetails_roomId(this.__wbg_ptr);
    return RoomId.__wrap(ret);
  }
};
if (Symbol.dispose) RoomPendingKeyBundleDetails.prototype[Symbol.dispose] = RoomPendingKeyBundleDetails.prototype.free;
var RoomSettings = class _RoomSettings {
  static __wrap(ptr) {
    const obj = Object.create(_RoomSettings.prototype);
    obj.__wbg_ptr = ptr;
    RoomSettingsFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    RoomSettingsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_roomsettings_free(ptr, 0);
  }
  /**
   * The encryption algorithm that should be used in the room.
   *
   * Should be one of the members of {@link EncryptionAlgorithm}.
   * @returns {EncryptionAlgorithm}
   */
  get algorithm() {
    const ret = wasm.__wbg_get_roomsettings_algorithm(this.__wbg_ptr);
    return ret;
  }
  /**
   * Whether state event encryption is enabled.
   * @returns {boolean}
   */
  get encryptStateEvents() {
    const ret = wasm.__wbg_get_roomsettings_encryptStateEvents(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Whether untrusted devices should receive room keys. If this is `false`,
   * they will be excluded from the conversation.
   * @returns {boolean}
   */
  get onlyAllowTrustedDevices() {
    const ret = wasm.__wbg_get_roomsettings_onlyAllowTrustedDevices(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * The maximum number of messages an encryption session should be used for,
   * before it is rotated.
   * @returns {number | undefined}
   */
  get sessionRotationPeriodMessages() {
    const ret = wasm.__wbg_get_roomsettings_sessionRotationPeriodMessages(this.__wbg_ptr);
    return ret[0] === 0 ? void 0 : ret[1];
  }
  /**
   * The maximum time, in milliseconds, that an encryption session should be
   * used for, before it is rotated.
   * @returns {number | undefined}
   */
  get sessionRotationPeriodMs() {
    const ret = wasm.__wbg_get_roomsettings_sessionRotationPeriodMs(this.__wbg_ptr);
    return ret[0] === 0 ? void 0 : ret[1];
  }
  /**
   * Create a new `RoomSettings` with default values.
   */
  constructor() {
    const ret = wasm.roomsettings_new();
    this.__wbg_ptr = ret;
    RoomSettingsFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * The encryption algorithm that should be used in the room.
   *
   * Should be one of the members of {@link EncryptionAlgorithm}.
   * @param {EncryptionAlgorithm} arg0
   */
  set algorithm(arg0) {
    wasm.__wbg_set_roomsettings_algorithm(this.__wbg_ptr, arg0);
  }
  /**
   * Whether state event encryption is enabled.
   * @param {boolean} arg0
   */
  set encryptStateEvents(arg0) {
    wasm.__wbg_set_roomsettings_encryptStateEvents(this.__wbg_ptr, arg0);
  }
  /**
   * Whether untrusted devices should receive room keys. If this is `false`,
   * they will be excluded from the conversation.
   * @param {boolean} arg0
   */
  set onlyAllowTrustedDevices(arg0) {
    wasm.__wbg_set_roomsettings_onlyAllowTrustedDevices(this.__wbg_ptr, arg0);
  }
  /**
   * The maximum number of messages an encryption session should be used for,
   * before it is rotated.
   * @param {number | null} [arg0]
   */
  set sessionRotationPeriodMessages(arg0) {
    wasm.__wbg_set_roomsettings_sessionRotationPeriodMessages(this.__wbg_ptr, !isLikeNone(arg0), isLikeNone(arg0) ? 0 : arg0);
  }
  /**
   * The maximum time, in milliseconds, that an encryption session should be
   * used for, before it is rotated.
   * @param {number | null} [arg0]
   */
  set sessionRotationPeriodMs(arg0) {
    wasm.__wbg_set_roomsettings_sessionRotationPeriodMs(this.__wbg_ptr, !isLikeNone(arg0), isLikeNone(arg0) ? 0 : arg0);
  }
};
if (Symbol.dispose) RoomSettings.prototype[Symbol.dispose] = RoomSettings.prototype.free;
var Sas = class _Sas {
  static __wrap(ptr) {
    const obj = Object.create(_Sas.prototype);
    obj.__wbg_ptr = ptr;
    SasFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    SasFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_sas_free(ptr, 0);
  }
  /**
   * Accept the SAS verification.
   *
   * This does nothing (and returns `undefined`) if the verification was
   * already accepted, otherwise it returns an `OutgoingVerificationRequest`
   * that needs to be sent out.
   * @returns {OutgoingVerificationRequest | undefined}
   */
  accept() {
    const ret = wasm.sas_accept(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Are we in a state where we can show the short auth string?
   * @returns {boolean}
   */
  canBePresented() {
    const ret = wasm.sas_canBePresented(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get info about the cancellation if the verification flow has
   * been cancelled.
   * @returns {CancelInfo | undefined}
   */
  cancelInfo() {
    const ret = wasm.sas_cancelInfo(this.__wbg_ptr);
    return ret === 0 ? void 0 : CancelInfo.__wrap(ret);
  }
  /**
   * Cancel the verification.
   *
   * This cancels the verification with given code (e.g. `m.user`).
   *
   * Returns either an `OutgoingVerificationRequest` which should be sent
   * out, or `undefined` if the verification is already cancelled.
   * @param {string} code
   * @returns {OutgoingVerificationRequest | undefined}
   */
  cancelWithCode(code) {
    const ptr0 = passStringToWasm0(code, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.sas_cancelWithCode(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Cancel the verification.
   *
   * Returns either an `OutgoingVerificationRequest` which should be sent
   * out, or `undefined` if the verification is already cancelled.
   * @returns {OutgoingVerificationRequest | undefined}
   */
  cancel() {
    const ret = wasm.sas_cancel(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Confirm the SAS verification.
   *
   * This confirms that the short auth strings match on both sides.
   *
   * Does nothing if we’re not in a state where we can confirm the
   * short auth string.
   *
   * Returns a `Promise` for an array of `OutgoingVerificationRequest`s.
   * @returns {Promise<OutgoingVerificationRequest[]>}
   */
  confirm() {
    const ret = wasm.sas_confirm(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the decimal version of the short auth string.
   *
   * Returns None if we can’t yet present the short auth string,
   * otherwise a tuple containing three 4-digit integers that
   * represent the short auth string.
   * @returns {Uint16Array | undefined}
   */
  decimals() {
    const ret = wasm.sas_decimals(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getArrayU16FromWasm0(ret[0], ret[1]).slice();
      wasm.__wbindgen_free(ret[0], ret[1] * 2, 2);
    }
    return v1;
  }
  /**
   * Get our own device ID.
   * @returns {DeviceId}
   */
  get deviceId() {
    const ret = wasm.sas_deviceId(this.__wbg_ptr);
    return DeviceId.__wrap(ret);
  }
  /**
   * Get the index of the emoji representing the short auth string
   *
   * Returns `undefined` if we can’t yet present the short auth
   * string, otherwise seven `u8` numbers in the range from 0 to 63
   * inclusive which can be converted to an emoji using [the
   * relevant specification
   * entry](https://spec.matrix.org/unstable/client-server-api/#sas-method-emoji).
   * @returns {Uint8Array | undefined}
   */
  emojiIndex() {
    const ret = wasm.sas_emojiIndex(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getArrayU8FromWasm0(ret[0], ret[1]).slice();
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
  /**
   * Get the emoji version of the short auth string.
   *
   * Returns `undefined` if we can't yet present the short auth string,
   * otherwise an array of seven `Emoji` objects.
   * @returns {Emoji[] | undefined}
   */
  emoji() {
    const ret = wasm.sas_emoji(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getArrayJsValueFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 4, 4);
    }
    return v1;
  }
  /**
   * Get the unique ID that identifies this SAS verification flow,
   * be either a to-device request ID or a room event ID.
   * @returns {string}
   */
  get flowId() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.sas_flowId(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Has the verification been accepted by both parties?
   * @returns {boolean}
   */
  hasBeenAccepted() {
    const ret = wasm.sas_hasBeenAccepted(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Have we confirmed that the short auth string matches?
   * @returns {boolean}
   */
  haveWeConfirmed() {
    const ret = wasm.sas_haveWeConfirmed(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is the SAS flow cancelled?
   * @returns {boolean}
   */
  isCancelled() {
    const ret = wasm.sas_isCancelled(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is the SAS flow done?
   * @returns {boolean}
   */
  isDone() {
    const ret = wasm.sas_isDone(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this a verification that is verifying one of our own
   * devices?
   * @returns {boolean}
   */
  isSelfVerification() {
    const ret = wasm.sas_isSelfVerification(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get the device ID of the other side.
   * @returns {DeviceId}
   */
  get otherDeviceId() {
    const ret = wasm.sas_otherDeviceId(this.__wbg_ptr);
    return DeviceId.__wrap(ret);
  }
  /**
   * Get the user id of the other side.
   * @returns {UserId}
   */
  get otherUserId() {
    const ret = wasm.sas_otherUserId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * Register a callback which will be called whenever there is an update to
   * the request.
   *
   * The `callback` is called with no parameters.
   * @param {() => Promise<void>} callback
   */
  registerChangesCallback(callback) {
    wasm.sas_registerChangesCallback(this.__wbg_ptr, callback);
  }
  /**
   * Get the room ID if the verification is happening inside a
   * room.
   * @returns {RoomId | undefined}
   */
  get roomId() {
    const ret = wasm.sas_roomId(this.__wbg_ptr);
    return ret === 0 ? void 0 : RoomId.__wrap(ret);
  }
  /**
   * Did this verification flow start from a verification request?
   * @returns {boolean}
   */
  startedFromRequest() {
    const ret = wasm.sas_startedFromRequest(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Does this verification flow support displaying emoji for the
   * short authentication string?
   * @returns {boolean}
   */
  supportsEmoji() {
    const ret = wasm.sas_supportsEmoji(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Has the SAS verification flow timed out?
   * @returns {boolean}
   */
  timedOut() {
    const ret = wasm.sas_timedOut(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Get our own user ID.
   * @returns {UserId}
   */
  get userId() {
    const ret = wasm.sas_userId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * True if we initiated the verification flow (ie, we sent the
   * `m.key.verification.request`).
   * @returns {boolean}
   */
  weStarted() {
    const ret = wasm.sas_weStarted(this.__wbg_ptr);
    return ret !== 0;
  }
};
if (Symbol.dispose) Sas.prototype[Symbol.dispose] = Sas.prototype.free;
var SecretsBundle = class _SecretsBundle {
  static __wrap(ptr) {
    const obj = Object.create(_SecretsBundle.prototype);
    obj.__wbg_ptr = ptr;
    SecretsBundleFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    SecretsBundleFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_secretsbundle_free(ptr, 0);
  }
  /**
   * The bundle of the backup decryption key and backup version if any.
   * @returns {BackupSecretsBundle | undefined}
   */
  get backupBundle() {
    const ret = wasm.secretsbundle_backupBundle(this.__wbg_ptr);
    return ret === 0 ? void 0 : BackupSecretsBundle.__wrap(ret);
  }
  /**
   * Deserialize the [`SecretsBundle`] from a JSON object.
   * @param {unknown} json
   * @returns {SecretsBundle}
   */
  static from_json(json) {
    const ret = wasm.secretsbundle_from_json(json);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return _SecretsBundle.__wrap(ret[0]);
  }
  /**
   * The seed of the master key encoded as unpadded base64.
   * @returns {string}
   */
  get masterKey() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.secretsbundle_masterKey(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The seed of the self signing key encoded as unpadded base64.
   * @returns {string}
   */
  get selfSigningKey() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.secretsbundle_selfSigningKey(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Serialize the [`SecretsBundle`] to a JSON object.
   * @returns {unknown}
   */
  to_json() {
    const ret = wasm.secretsbundle_to_json(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * The seed of the user signing key encoded as unpadded base64.
   * @returns {string}
   */
  get userSigningKey() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.secretsbundle_userSigningKey(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) SecretsBundle.prototype[Symbol.dispose] = SecretsBundle.prototype.free;
var ServerName = class _ServerName {
  static __wrap(ptr) {
    const obj = Object.create(_ServerName.prototype);
    obj.__wbg_ptr = ptr;
    ServerNameFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    ServerNameFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_servername_free(ptr, 0);
  }
  /**
   * Returns the host of the server name.
   *
   * That is: Return the part of the server before `:<port>` or the
   * full server name if there is no port.
   * @returns {string}
   */
  get host() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.servername_host(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Returns true if and only if the server name is an IPv4 or IPv6
   * address.
   * @returns {boolean}
   */
  isIpLiteral() {
    const ret = wasm.servername_isIpLiteral(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Parse/validate and create a new `ServerName`.
   * @param {string} name
   */
  constructor(name) {
    const ptr0 = passStringToWasm0(name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.servername_new(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    ServerNameFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Returns the port of the server name if any.
   * @returns {number | undefined}
   */
  get port() {
    const ret = wasm.servername_port(this.__wbg_ptr);
    return ret === 16777215 ? void 0 : ret;
  }
};
if (Symbol.dispose) ServerName.prototype[Symbol.dispose] = ServerName.prototype.free;
var ShieldColor = Object.freeze({
  /**
   * Important warning
   */
  Red: 0,
  "0": "Red",
  /**
   * Low warning
   */
  Grey: 1,
  "1": "Grey",
  /**
   * No warning
   */
  None: 2,
  "2": "None"
});
var ShieldState = class _ShieldState {
  static __wrap(ptr) {
    const obj = Object.create(_ShieldState.prototype);
    obj.__wbg_ptr = ptr;
    ShieldStateFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    ShieldStateFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_shieldstate_free(ptr, 0);
  }
  /**
   * A machine-readable representation of the authenticity for a
   * `ShieldState`.
   * @returns {ShieldStateCode | undefined}
   */
  get code() {
    const ret = wasm.__wbg_get_shieldstate_code(this.__wbg_ptr);
    return ret === 6 ? void 0 : ret;
  }
  /**
   * The shield color
   * @returns {ShieldColor}
   */
  get color() {
    const ret = wasm.__wbg_get_shieldstate_color(this.__wbg_ptr);
    return ret;
  }
  /**
   * A machine-readable representation of the authenticity for a
   * `ShieldState`.
   * @param {ShieldStateCode | null} [arg0]
   */
  set code(arg0) {
    wasm.__wbg_set_shieldstate_code(this.__wbg_ptr, isLikeNone(arg0) ? 6 : arg0);
  }
  /**
   * The shield color
   * @param {ShieldColor} arg0
   */
  set color(arg0) {
    wasm.__wbg_set_shieldstate_color(this.__wbg_ptr, arg0);
  }
  /**
   * Error message that can be displayed as a tooltip
   * @returns {string | undefined}
   */
  get message() {
    const ret = wasm.shieldstate_message(this.__wbg_ptr);
    let v1;
    if (ret[0] !== 0) {
      v1 = getStringFromWasm0(ret[0], ret[1]);
      wasm.__wbindgen_free(ret[0], ret[1] * 1, 1);
    }
    return v1;
  }
};
if (Symbol.dispose) ShieldState.prototype[Symbol.dispose] = ShieldState.prototype.free;
var ShieldStateCode = Object.freeze({
  /**
   * Not enough information available to check the authenticity.
   */
  AuthenticityNotGuaranteed: 0,
  "0": "AuthenticityNotGuaranteed",
  /**
   * The sending device isn't yet known by the Client.
   */
  UnknownDevice: 1,
  "1": "UnknownDevice",
  /**
   * The sending device hasn't been verified by the sender.
   */
  UnsignedDevice: 2,
  "2": "UnsignedDevice",
  /**
   * The sender hasn't been verified by the Client's user.
   */
  UnverifiedIdentity: 3,
  "3": "UnverifiedIdentity",
  /**
   * The sender was previously verified but changed their identity.
   */
  VerificationViolation: 4,
  "4": "VerificationViolation",
  /**
   * The `sender` field on the event does not match the owner of the device
   * that established the Megolm session.
   */
  MismatchedSender: 5,
  "5": "MismatchedSender"
});
var Signature = class _Signature {
  static __wrap(ptr) {
    const obj = Object.create(_Signature.prototype);
    obj.__wbg_ptr = ptr;
    SignatureFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    SignatureFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_signature_free(ptr, 0);
  }
  /**
   * Get the Ed25519 signature, if this is one.
   * @returns {Ed25519Signature | undefined}
   */
  get ed25519() {
    const ret = wasm.signature_ed25519(this.__wbg_ptr);
    return ret === 0 ? void 0 : Ed25519Signature.__wrap(ret);
  }
  /**
   * Convert the signature to a base64 encoded string.
   * @returns {string}
   */
  toBase64() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.signature_toBase64(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) Signature.prototype[Symbol.dispose] = Signature.prototype.free;
var SignatureState = Object.freeze({
  /**
   * The signature is missing.
   */
  Missing: 0,
  "0": "Missing",
  /**
   * The signature is invalid.
   */
  Invalid: 1,
  "1": "Invalid",
  /**
   * The signature is valid but the device or user identity that created the
   * signature is not trusted.
   */
  ValidButNotTrusted: 2,
  "2": "ValidButNotTrusted",
  /**
   * The signature is valid and the device or user identity that created the
   * signature is trusted.
   */
  ValidAndTrusted: 3,
  "3": "ValidAndTrusted"
});
var SignatureUploadRequest = class _SignatureUploadRequest {
  static __wrap(ptr) {
    const obj = Object.create(_SignatureUploadRequest.prototype);
    obj.__wbg_ptr = ptr;
    SignatureUploadRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    SignatureUploadRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_signatureuploadrequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the payload of the request
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_signatureuploadrequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * The request ID.
   * Some signature upload will have to an `id` field, some won't.
   * They have one when they are created automatically during an interactive
   * verification, otherwise they don't.
   * @returns {string | undefined}
   */
  get id() {
    const ret = wasm.__wbg_get_signatureuploadrequest_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `SignatureUploadRequest`.
   * @param {string} id
   * @param {string} signed_keys
   */
  constructor(id, signed_keys) {
    const ret = wasm.signatureuploadrequest_new(id, signed_keys);
    this.__wbg_ptr = ret;
    SignatureUploadRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get its request type.
   * @returns {RequestType}
   */
  get type() {
    const ret = wasm.signatureuploadrequest_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) SignatureUploadRequest.prototype[Symbol.dispose] = SignatureUploadRequest.prototype.free;
var SignatureVerification = class _SignatureVerification {
  static __wrap(ptr) {
    const obj = Object.create(_SignatureVerification.prototype);
    obj.__wbg_ptr = ptr;
    SignatureVerificationFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    SignatureVerificationFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_signatureverification_free(ptr, 0);
  }
  /**
   * Give the backup signature state from the current device.
   * See SignatureState for values
   * @returns {SignatureState}
   */
  get deviceState() {
    const ret = wasm.signatureverification_deviceState(this.__wbg_ptr);
    return ret;
  }
  /**
   * Is the result considered to be trusted?
   *
   * This tells us if the result has a valid signature from any of the
   * following:
   *
   * * Our own device
   * * Our own user identity, provided the identity is trusted as well
   * * Any of our own devices, provided the device is trusted as well
   * @returns {boolean}
   */
  trusted() {
    const ret = wasm.signatureverification_trusted(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Give the backup signature state from the current user identity.
   * See SignatureState for values
   * @returns {SignatureState}
   */
  get userState() {
    const ret = wasm.signatureverification_userState(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) SignatureVerification.prototype[Symbol.dispose] = SignatureVerification.prototype.free;
var Signatures = class _Signatures {
  static __wrap(ptr) {
    const obj = Object.create(_Signatures.prototype);
    obj.__wbg_ptr = ptr;
    SignaturesFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    SignaturesFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_signatures_free(ptr, 0);
  }
  /**
   * Add the given signature from the given signer and the given key ID to
   * the collection.
   * @param {UserId} signer
   * @param {DeviceKeyId} key_id
   * @param {Ed25519Signature} signature
   * @returns {MaybeSignature | undefined}
   */
  addSignature(signer, key_id, signature) {
    _assertClass(signer, UserId);
    _assertClass(key_id, DeviceKeyId);
    _assertClass(signature, Ed25519Signature);
    const ret = wasm.signatures_addSignature(this.__wbg_ptr, signer.__wbg_ptr, key_id.__wbg_ptr, signature.__wbg_ptr);
    return ret === 0 ? void 0 : MaybeSignature.__wrap(ret);
  }
  /**
   * Get the json with all signatures
   * @returns {string}
   */
  asJSON() {
    const ret = wasm.signatures_asJSON(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Remove all the signatures we currently hold.
   */
  clear() {
    wasm.signatures_clear(this.__wbg_ptr);
  }
  /**
   * How many signatures do we currently hold.
   * @returns {number}
   */
  get count() {
    const ret = wasm.signatures_count(this.__wbg_ptr);
    return ret >>> 0;
  }
  /**
   * Try to find an Ed25519 signature from the given signer with
   * the given key ID.
   * @param {UserId} signer
   * @param {DeviceKeyId} key_id
   * @returns {Ed25519Signature | undefined}
   */
  getSignature(signer, key_id) {
    _assertClass(signer, UserId);
    _assertClass(key_id, DeviceKeyId);
    const ret = wasm.signatures_getSignature(this.__wbg_ptr, signer.__wbg_ptr, key_id.__wbg_ptr);
    return ret === 0 ? void 0 : Ed25519Signature.__wrap(ret);
  }
  /**
   * Get the map of signatures that belong to the given user.
   * @param {UserId} signer
   * @returns {Map<string, MaybeSignature> | undefined}
   */
  get(signer) {
    _assertClass(signer, UserId);
    const ret = wasm.signatures_get(this.__wbg_ptr, signer.__wbg_ptr);
    return ret;
  }
  /**
   * Do we hold any signatures or is our collection completely
   * empty.
   * @returns {boolean}
   */
  isEmpty() {
    const ret = wasm.signatures_isEmpty(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Creates a new, empty, signatures collection.
   */
  constructor() {
    const ret = wasm.signatures_new();
    this.__wbg_ptr = ret;
    SignaturesFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
};
if (Symbol.dispose) Signatures.prototype[Symbol.dispose] = Signatures.prototype.free;
var StoreHandle = class _StoreHandle {
  static __wrap(ptr) {
    const obj = Object.create(_StoreHandle.prototype);
    obj.__wbg_ptr = ptr;
    StoreHandleFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    StoreHandleFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_storehandle_free(ptr, 0);
  }
  /**
   * Open a crypto store based on IndexedDB, using the given key for
   * encryption.
   *
   * # Arguments
   *
   * * `store_name` - The name that should be used to open the IndexedDB
   *   based database.
   *
   * * `store_key` - The key that should be used to encrypt the store, for
   *   IndexedDB-based stores. Must be a 32-byte array.
   *
   * * `logger` - An optional logger instance to use for writing log messages
   *   during the open operation. An instance of `JsLogger`.
   * @param {string} store_name
   * @param {Uint8Array | number[]} store_key
   * @param {JsLogger} [logger]
   * @returns {Promise<StoreHandle>}
   */
  static openWithKey(store_name, store_key, logger) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passStringToWasm0(store_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passArray8ToWasm0(store_key, wasm.__wbindgen_malloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.storehandle_openWithKey(ptr0, len0, ptr1, len1, isLikeNone(logger) ? 0 : addToExternrefTable0(logger));
    return ret;
  }
  /**
   * Open a crypto store.
   *
   * The created store will be based on IndexedDB if a `store_name` is
   * provided; otherwise it will be based on a memory store and once the
   * objects is dropped, the keys will be lost.
   *
   * # Arguments
   *
   * * `store_name` - The name that should be used to open the IndexedDB
   *   based database. If this isn't provided, a memory-only store will be
   *   used. *Note* the memory-only store will lose your E2EE keys when the
   *   `StoreHandle` gets dropped.
   *
   * * `store_passphrase` - The passphrase that should be used to encrypt the
   *   store, for IndexedDB-based stores
   *
   * * `logger` - An optional logger instance to use for writing log messages
   *   during the open operation. An instance of `JsLogger`.
   * @param {string | null | undefined} store_name
   * @param {string | null | undefined} store_passphrase
   * @param {JsLogger} [logger]
   * @returns {Promise<StoreHandle>}
   */
  static open(store_name, store_passphrase, logger) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = isLikeNone(store_name) ? 0 : passStringToWasm0(store_name, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = isLikeNone(store_passphrase) ? 0 : passStringToWasm0(store_passphrase, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.storehandle_open(ptr0, len0, ptr1, len1, isLikeNone(logger) ? 0 : addToExternrefTable0(logger));
    return ret;
  }
};
if (Symbol.dispose) StoreHandle.prototype[Symbol.dispose] = StoreHandle.prototype.free;
var StoredRoomKeyBundleData = class _StoredRoomKeyBundleData {
  static __wrap(ptr) {
    const obj = Object.create(_StoredRoomKeyBundleData.prototype);
    obj.__wbg_ptr = ptr;
    StoredRoomKeyBundleDataFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    StoredRoomKeyBundleDataFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_storedroomkeybundledata_free(ptr, 0);
  }
  /**
   * The JSON-encoded encryption info for the key bundle.
   *
   * @deprecated Should not be used within applications.
   * @returns {string}
   */
  get encryptionInfo() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.storedroomkeybundledata_encryptionInfo(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The room that these keys are for.
   * @returns {RoomId}
   */
  get roomId() {
    const ret = wasm.storedroomkeybundledata_roomId(this.__wbg_ptr);
    return RoomId.__wrap(ret);
  }
  /**
   * The user that sent us this data.
   * @returns {UserId}
   */
  get senderUser() {
    const ret = wasm.storedroomkeybundledata_senderUser(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * The location of the bundle.
   * @returns {string}
   */
  get url() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.storedroomkeybundledata_url(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) StoredRoomKeyBundleData.prototype[Symbol.dispose] = StoredRoomKeyBundleData.prototype.free;
var ToDeviceEncryptionInfo = class _ToDeviceEncryptionInfo {
  static __wrap(ptr) {
    const obj = Object.create(_ToDeviceEncryptionInfo.prototype);
    obj.__wbg_ptr = ptr;
    ToDeviceEncryptionInfoFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    ToDeviceEncryptionInfoFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_todeviceencryptioninfo_free(ptr, 0);
  }
  /**
   * The base64-encoded public Curve25519 key of the device that encrypted
   * the message.
   * @returns {string}
   */
  get senderCurve25519Key() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.__wbg_get_todeviceencryptioninfo_senderCurve25519Key(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * The device ID of the device that sent us the to-device message.
   *
   * Could be `undefined` in the case where the to-device message sender
   * checks are delayed. There is no delay for to-device messages other
   * than `m.room_key`, so this will always be truthy for other
   * message types (the decryption would fail if the sender device keys
   * cannot be found).
   *
   * Note this is untrusted data unless {@link isSenderVerified} is true.
   * @returns {DeviceId | undefined}
   */
  get senderDevice() {
    const ret = wasm.__wbg_get_todeviceencryptioninfo_senderDevice(this.__wbg_ptr);
    return ret === 0 ? void 0 : DeviceId.__wrap(ret);
  }
  /**
   * The user ID of the sender of the event.
   *
   * Note this is untrusted data unless {@link isSenderVerified} is true.
   * @returns {UserId}
   */
  get sender() {
    const ret = wasm.__wbg_get_todeviceencryptioninfo_sender(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * The base64-encoded public Curve25519 key of the device that encrypted
   * the message.
   * @param {string} arg0
   */
  set senderCurve25519Key(arg0) {
    const ptr0 = passStringToWasm0(arg0, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    wasm.__wbg_set_todeviceencryptioninfo_senderCurve25519Key(this.__wbg_ptr, ptr0, len0);
  }
  /**
   * The device ID of the device that sent us the to-device message.
   *
   * Could be `undefined` in the case where the to-device message sender
   * checks are delayed. There is no delay for to-device messages other
   * than `m.room_key`, so this will always be truthy for other
   * message types (the decryption would fail if the sender device keys
   * cannot be found).
   *
   * Note this is untrusted data unless {@link isSenderVerified} is true.
   * @param {DeviceId | null} [arg0]
   */
  set senderDevice(arg0) {
    let ptr0 = 0;
    if (!isLikeNone(arg0)) {
      _assertClass(arg0, DeviceId);
      ptr0 = arg0.__destroy_into_raw();
    }
    wasm.__wbg_set_todeviceencryptioninfo_senderDevice(this.__wbg_ptr, ptr0);
  }
  /**
   * The user ID of the sender of the event.
   *
   * Note this is untrusted data unless {@link isSenderVerified} is true.
   * @param {UserId} arg0
   */
  set sender(arg0) {
    _assertClass(arg0, UserId);
    var ptr0 = arg0.__destroy_into_raw();
    wasm.__wbg_set_todeviceencryptioninfo_sender(this.__wbg_ptr, ptr0);
  }
  /**
   * Returns whether the sender device is in a verified state.
   * This reflects the state at the time of decryption.
   * @returns {boolean}
   */
  isSenderVerified() {
    const ret = wasm.todeviceencryptioninfo_isSenderVerified(this.__wbg_ptr);
    return ret !== 0;
  }
};
if (Symbol.dispose) ToDeviceEncryptionInfo.prototype[Symbol.dispose] = ToDeviceEncryptionInfo.prototype.free;
var ToDeviceRequest = class _ToDeviceRequest {
  static __wrap(ptr) {
    const obj = Object.create(_ToDeviceRequest.prototype);
    obj.__wbg_ptr = ptr;
    ToDeviceRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    ToDeviceRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_todevicerequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the rest of the payload: `messages`.
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_todevicerequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * A string representing the type of event being sent to each devices.
   * @returns {string}
   */
  get event_type() {
    const ret = wasm.__wbg_get_todevicerequest_event_type(this.__wbg_ptr);
    return ret;
  }
  /**
   * The request ID.
   * For to-device request this would be the same value as `txn_id`. It is
   * exposed also as `id` so that the js bindings are consistent with the
   * other request types by using this field to mark as sent.
   * @returns {string}
   */
  get id() {
    const ret = wasm.__wbg_get_todevicerequest_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * A string representing a request identifier unique to the access token
   * used to send the request.
   * @returns {string}
   */
  get txn_id() {
    const ret = wasm.__wbg_get_todevicerequest_txn_id(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `ToDeviceRequest`.
   * @param {string} id
   * @param {string} event_type
   * @param {string} txn_id
   * @param {string} body
   */
  constructor(id, event_type, txn_id, body) {
    const ret = wasm.todevicerequest_new(id, event_type, txn_id, body);
    this.__wbg_ptr = ret;
    ToDeviceRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Get its request type.
   * @returns {RequestType}
   */
  get type() {
    const ret = wasm.todevicerequest_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) ToDeviceRequest.prototype[Symbol.dispose] = ToDeviceRequest.prototype.free;
var ToDeviceUnableToDecryptInfo = class _ToDeviceUnableToDecryptInfo {
  static __wrap(ptr) {
    const obj = Object.create(_ToDeviceUnableToDecryptInfo.prototype);
    obj.__wbg_ptr = ptr;
    ToDeviceUnableToDecryptInfoFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    ToDeviceUnableToDecryptInfoFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_todeviceunabletodecryptinfo_free(ptr, 0);
  }
  /**
   * Reason code for the decryption failure
   * @returns {ToDeviceUnableToDecryptReason}
   */
  get reason() {
    const ret = wasm.__wbg_get_todeviceunabletodecryptinfo_reason(this.__wbg_ptr);
    return ret;
  }
  /**
   * Reason code for the decryption failure
   * @param {ToDeviceUnableToDecryptReason} arg0
   */
  set reason(arg0) {
    wasm.__wbg_set_todeviceunabletodecryptinfo_reason(this.__wbg_ptr, arg0);
  }
};
if (Symbol.dispose) ToDeviceUnableToDecryptInfo.prototype[Symbol.dispose] = ToDeviceUnableToDecryptInfo.prototype.free;
var ToDeviceUnableToDecryptReason = Object.freeze({
  /**
   * An error occurred while encrypting the event. This covers all
   * `OlmError` types.
   */
  DecryptionFailure: 0,
  "0": "DecryptionFailure",
  /**
   * We refused to decrypt the message because the sender's device is not
   * verified, or more generally, the sender's identity did not match the
   * trust requirement we were asked to provide.
   */
  UnverifiedSenderDevice: 1,
  "1": "UnverifiedSenderDevice",
  /**
   * We have no `OlmMachine`. This should not happen unless we forget to set
   * things up by calling `OlmMachine::activate()`.
   */
  NoOlmMachine: 2,
  "2": "NoOlmMachine",
  /**
   * The Matrix SDK was compiled without encryption support.
   */
  EncryptionIsDisabled: 3,
  "3": "EncryptionIsDisabled"
});
var Tracing = class {
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    TracingFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_tracing_free(ptr, 0);
  }
  /**
   * Check whether the `tracing` feature has been enabled.
   *
   * @deprecated: `tracing` is now always enabled.
   * @returns {boolean}
   */
  static isAvailable() {
    const ret = wasm.tracing_isAvailable();
    return ret !== 0;
  }
  /**
   * Install the tracing layer.
   * @param {LoggerLevel} min_level
   */
  constructor(min_level) {
    const ret = wasm.tracing_new(min_level);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    TracingFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Re-define the minimum logger level.
   * @param {LoggerLevel} min_level
   */
  set minLevel(min_level) {
    const ret = wasm.tracing_set_minLevel(this.__wbg_ptr, min_level);
    if (ret[1]) {
      throw takeFromExternrefTable0(ret[0]);
    }
  }
  /**
   * Turn the logger off, i.e. it no longer emits logs.
   */
  turnOff() {
    const ret = wasm.tracing_turnOff(this.__wbg_ptr);
    if (ret[1]) {
      throw takeFromExternrefTable0(ret[0]);
    }
  }
  /**
   * Turn the logger on, i.e. it emits logs again if it was turned
   * off.
   */
  turnOn() {
    const ret = wasm.tracing_turnOn(this.__wbg_ptr);
    if (ret[1]) {
      throw takeFromExternrefTable0(ret[0]);
    }
  }
};
if (Symbol.dispose) Tracing.prototype[Symbol.dispose] = Tracing.prototype.free;
var TrustRequirement = Object.freeze({
  /**
   * Decrypt events from everyone regardless of trust
   */
  Untrusted: 0,
  "0": "Untrusted",
  /**
   * Only decrypt events from cross-signed or legacy devices
   */
  CrossSignedOrLegacy: 1,
  "1": "CrossSignedOrLegacy",
  /**
   * Only decrypt events from cross-signed devices
   */
  CrossSigned: 2,
  "2": "CrossSigned"
});
var UTDToDeviceEvent = class _UTDToDeviceEvent {
  static __wrap(ptr) {
    const obj = Object.create(_UTDToDeviceEvent.prototype);
    obj.__wbg_ptr = ptr;
    UTDToDeviceEventFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    UTDToDeviceEventFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_utdtodeviceevent_free(ptr, 0);
  }
  /**
   * The original message (of type `m.room.encrypted`) that failed to be
   * decrypted, encoded as JSON.
   * @returns {string}
   */
  get rawEvent() {
    const ret = wasm.__wbg_get_utdtodeviceevent_rawEvent(this.__wbg_ptr);
    return ret;
  }
  /**
   * Information on the reason we failed to decrypt
   * @returns {ToDeviceUnableToDecryptInfo}
   */
  get utdInfo() {
    const ret = wasm.__wbg_get_utdtodeviceevent_utdInfo(this.__wbg_ptr);
    return ToDeviceUnableToDecryptInfo.__wrap(ret);
  }
  /**
   * The type of processed to-device event. Always {@link
   * ProcessedToDeviceEventType.UnableToDecrypt} for this type.
   * @returns {ProcessedToDeviceEventType}
   */
  get type() {
    const ret = wasm.utdtodeviceevent_type(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) UTDToDeviceEvent.prototype[Symbol.dispose] = UTDToDeviceEvent.prototype.free;
var UnidirectionalRecipientChannel = class _UnidirectionalRecipientChannel {
  static __wrap(ptr) {
    const obj = Object.create(_UnidirectionalRecipientChannel.prototype);
    obj.__wbg_ptr = ptr;
    UnidirectionalRecipientChannelFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    UnidirectionalRecipientChannelFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_unidirectionalrecipientchannel_free(ptr, 0);
  }
  /**
   * Seal the given plaintext using the associated data and this
   * `UnidirectionalRecipientChannel`.
   *
   * This method will encrypt the given plaintext for the other side of this
   * channel and fully establish the HPKE channel, enabling bidirectional
   * communication.
   * @param {string} initial_response
   * @param {Uint8Array | number[]} aad
   * @returns {BidirectionalCreationResult}
   */
  establishBidirectionalChannel(initial_response, aad) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passStringToWasm0(initial_response, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passArray8ToWasm0(aad, wasm.__wbindgen_malloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.unidirectionalrecipientchannel_establishBidirectionalChannel(this.__wbg_ptr, ptr0, len0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return BidirectionalCreationResult.__wrap(ret[0]);
  }
};
if (Symbol.dispose) UnidirectionalRecipientChannel.prototype[Symbol.dispose] = UnidirectionalRecipientChannel.prototype.free;
var UnidirectionalSenderChannel = class _UnidirectionalSenderChannel {
  static __wrap(ptr) {
    const obj = Object.create(_UnidirectionalSenderChannel.prototype);
    obj.__wbg_ptr = ptr;
    UnidirectionalSenderChannelFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    UnidirectionalSenderChannelFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_unidirectionalsenderchannel_free(ptr, 0);
  }
  /**
   * Open the initial response using the associated data and this
   * `UnidirectionalSenderChannel`.
   *
   * This method will decrypt the given message coming from the other side of
   * this channel and fully establish the HPKE channel, enabling
   * bidirectional communication.
   * @param {string} initial_response
   * @param {Uint8Array | number[]} aad
   * @returns {BidirectionalCreationResult}
   */
  establishBidirectionalChannel(initial_response, aad) {
    let ptr0, len0, ptr1, len1;
    try {
      ptr0 = passStringToWasm0(initial_response, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
      len0 = WASM_VECTOR_LEN;
      ptr1 = passArray8ToWasm0(aad, wasm.__wbindgen_malloc);
      len1 = WASM_VECTOR_LEN;
    } catch (e) {
      if (ptr1) {
        wasm.__wbindgen_free(ptr1, len1 * 1, 1);
      }
      if (ptr0) {
        wasm.__wbindgen_free(ptr0, len0 * 1, 1);
      }
      throw e;
    }
    const ret = wasm.unidirectionalsenderchannel_establishBidirectionalChannel(this.__wbg_ptr, ptr0, len0, ptr1, len1);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return BidirectionalCreationResult.__wrap(ret[0]);
  }
};
if (Symbol.dispose) UnidirectionalSenderChannel.prototype[Symbol.dispose] = UnidirectionalSenderChannel.prototype.free;
var UploadSigningKeysRequest = class _UploadSigningKeysRequest {
  static __wrap(ptr) {
    const obj = Object.create(_UploadSigningKeysRequest.prototype);
    obj.__wbg_ptr = ptr;
    UploadSigningKeysRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    UploadSigningKeysRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_uploadsigningkeysrequest_free(ptr, 0);
  }
  /**
   * A JSON-encoded object containing the rest of the payload: `master_key`,
   * `self_signing_key`, `user_signing_key`.
   *
   * It represents the body of the HTTP request.
   * @returns {string}
   */
  get body() {
    const ret = wasm.__wbg_get_uploadsigningkeysrequest_body(this.__wbg_ptr);
    return ret;
  }
  /**
   * Create a new `UploadSigningKeysRequest`.
   * @param {string} body
   */
  constructor(body) {
    const ret = wasm.uploadsigningkeysrequest_new(body);
    this.__wbg_ptr = ret;
    UploadSigningKeysRequestFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
};
if (Symbol.dispose) UploadSigningKeysRequest.prototype[Symbol.dispose] = UploadSigningKeysRequest.prototype.free;
var UserDevices = class _UserDevices {
  static __wrap(ptr) {
    const obj = Object.create(_UserDevices.prototype);
    obj.__wbg_ptr = ptr;
    UserDevicesFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    UserDevicesFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_userdevices_free(ptr, 0);
  }
  /**
   * Iterator over all the devices of the user devices.
   * @returns {Device[]}
   */
  devices() {
    const ret = wasm.userdevices_devices(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the specific device with the given device ID.
   * @param {DeviceId} device_id
   * @returns {Device | undefined}
   */
  get(device_id) {
    _assertClass(device_id, DeviceId);
    const ret = wasm.userdevices_get(this.__wbg_ptr, device_id.__wbg_ptr);
    return ret === 0 ? void 0 : Device.__wrap(ret);
  }
  /**
   * Returns true if there is at least one devices of this user
   * that is considered to be verified, false otherwise.
   *
   * This won't consider your own device as verified, as your own
   * device is always implicitly verified.
   * @returns {boolean}
   */
  isAnyVerified() {
    const ret = wasm.userdevices_isAnyVerified(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Array over all the device IDs of the user devices.
   * @returns {DeviceId[]}
   */
  keys() {
    const ret = wasm.userdevices_keys(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) UserDevices.prototype[Symbol.dispose] = UserDevices.prototype.free;
var UserId = class _UserId {
  static __wrap(ptr) {
    const obj = Object.create(_UserId.prototype);
    obj.__wbg_ptr = ptr;
    UserIdFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  static __unwrap(jsValue) {
    if (!(jsValue instanceof _UserId)) {
      return 0;
    }
    return jsValue.__destroy_into_raw();
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    UserIdFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_userid_free(ptr, 0);
  }
  /**
   * Create a clone of this `UserId`.
   *
   * This can be useful when passing a `UserId` instance to methods such as
   * {@link OlmMachine.updateTrackedUsers} which destroy the instance.
   * @returns {UserId}
   */
  clone() {
    const ret = wasm.userid_clone(this.__wbg_ptr);
    return _UserId.__wrap(ret);
  }
  /**
   * Whether this user ID is a historical one.
   *
   * A historical user ID is one that doesn't conform to the latest
   * specification of the user ID grammar but is still accepted
   * because it was previously allowed.
   * @returns {boolean}
   */
  isHistorical() {
    const ret = wasm.userid_isHistorical(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Returns the user's localpart.
   * @returns {string}
   */
  get localpart() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.userid_localpart(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Parse/validate and create a new `UserId`.
   * @param {string} id
   */
  constructor(id) {
    const ptr0 = passStringToWasm0(id, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
    const len0 = WASM_VECTOR_LEN;
    const ret = wasm.userid_new(ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    this.__wbg_ptr = ret[0];
    UserIdFinalization.register(this, this.__wbg_ptr, this);
    return this;
  }
  /**
   * Returns the server name of the user ID.
   * @returns {ServerName}
   */
  get serverName() {
    const ret = wasm.userid_serverName(this.__wbg_ptr);
    return ServerName.__wrap(ret);
  }
  /**
   * Return the user ID as a string.
   * @returns {string}
   */
  toString() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.userid_toString(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
};
if (Symbol.dispose) UserId.prototype[Symbol.dispose] = UserId.prototype.free;
var VerificationMethod = Object.freeze({
  /**
   * The `m.sas.v1` verification method.
   *
   * SAS means Short Authentication String.
   */
  SasV1: 0,
  "0": "SasV1",
  /**
   * The `m.qr_code.scan.v1` verification method.
   */
  QrCodeScanV1: 1,
  "1": "QrCodeScanV1",
  /**
   * The `m.qr_code.show.v1` verification method.
   */
  QrCodeShowV1: 2,
  "2": "QrCodeShowV1",
  /**
   * The `m.reciprocate.v1` verification method.
   */
  ReciprocateV1: 3,
  "3": "ReciprocateV1"
});
var VerificationRequest = class _VerificationRequest {
  static __wrap(ptr) {
    const obj = Object.create(_VerificationRequest.prototype);
    obj.__wbg_ptr = ptr;
    VerificationRequestFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    VerificationRequestFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_verificationrequest_free(ptr, 0);
  }
  /**
   * Accept the verification request signaling that our client
   * supports the given verification methods.
   *
   * `methods` represents the methods that we should advertise as
   * supported by us.
   *
   * It returns either a `ToDeviceRequest`, a `RoomMessageRequest`
   * or `undefined`.
   * @param {VerificationMethod[]} methods
   * @returns {OutgoingVerificationRequest | undefined}
   */
  acceptWithMethods(methods) {
    let len0, ptr0;
    try {
      len0 = methods.length;
      ptr0 = wasm.__wbindgen_malloc(len0 * 8, 8) >>> 0;
      const view0 = getDataViewMemory0();
      for (let j0 = 0; j0 < len0; j0++) {
        const e0 = methods[j0];
        const p0 = ptr0 + j0 * 8;
        view0.setFloat64(p0 + 0, e0, true);
      }
    } catch (e) {
      if (ptr0) wasm.__wbindgen_free(ptr0, len0 * 8, 8);
      throw e;
    }
    const ret = wasm.verificationrequest_acceptWithMethods(this.__wbg_ptr, ptr0, len0);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Accept the verification request.
   *
   * This method will accept the request and signal that it
   * supports the `m.sas.v1`, the `m.qr_code.show.v1`, and
   * `m.reciprocate.v1` method.
   *
   * `m.qr_code.show.v1` will only be signaled if the `qrcode`
   * feature is enabled. This feature is disabled by default. If
   * it's enabled and QR code scanning should be supported or QR
   * code showing shouldn't be supported the `accept_with_methods`
   * method should be used instead.
   *
   * It returns either a `ToDeviceRequest`, a `RoomMessageRequest`
   * or `undefined`.
   * @returns {OutgoingVerificationRequest | undefined}
   */
  accept() {
    const ret = wasm.verificationrequest_accept(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Get info about the cancellation if the verification request
   * has been cancelled.
   * @returns {CancelInfo | undefined}
   */
  get cancelInfo() {
    const ret = wasm.verificationrequest_cancelInfo(this.__wbg_ptr);
    return ret === 0 ? void 0 : CancelInfo.__wrap(ret);
  }
  /**
   * Cancel the verification request.
   *
   * It returns either a `ToDeviceRequest`, a `RoomMessageRequest`
   * or `undefined`.
   * @returns {OutgoingVerificationRequest | undefined}
   */
  cancel() {
    const ret = wasm.verificationrequest_cancel(this.__wbg_ptr);
    if (ret[2]) {
      throw takeFromExternrefTable0(ret[1]);
    }
    return takeFromExternrefTable0(ret[0]);
  }
  /**
   * Get the unique ID of this verification request.
   * @returns {string}
   */
  get flowId() {
    let deferred1_0;
    let deferred1_1;
    try {
      const ret = wasm.verificationrequest_flowId(this.__wbg_ptr);
      deferred1_0 = ret[0];
      deferred1_1 = ret[1];
      return getStringFromWasm0(ret[0], ret[1]);
    } finally {
      wasm.__wbindgen_free(deferred1_0, deferred1_1, 1);
    }
  }
  /**
   * Generate a QR code that can be used by another client to start
   * a QR code based verification.
   *
   * Returns a `Qr` or `undefined`.
   * @returns {Promise<Qr | undefined>}
   */
  generateQrCode() {
    const ret = wasm.verificationrequest_generateQrCode(this.__wbg_ptr);
    return ret;
  }
  /**
   * If this request has transitioned into a concrete verification
   * flow (and not yet been completed or cancelled), returns a `Verification`
   * object.
   *
   * Returns: a `Sas`, a `Qr`, or `undefined`.
   * @returns {Sas | Qr | undefined}
   */
  getVerification() {
    const ret = wasm.verificationrequest_getVerification(this.__wbg_ptr);
    return ret;
  }
  /**
   * Has the verification flow that was started with this request
   * been cancelled?
   * @returns {boolean}
   */
  isCancelled() {
    const ret = wasm.verificationrequest_isCancelled(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Has the verification flow that was started with this request
   * finished?
   * @returns {boolean}
   */
  isDone() {
    const ret = wasm.verificationrequest_isDone(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Has the verification request been answered by another device?
   * @returns {boolean}
   */
  isPassive() {
    const ret = wasm.verificationrequest_isPassive(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is the verification request ready to start a verification flow?
   * @returns {boolean}
   */
  isReady() {
    const ret = wasm.verificationrequest_isReady(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Is this a verification that is verifying one of our own
   * devices?
   * @returns {boolean}
   */
  isSelfVerification() {
    const ret = wasm.verificationrequest_isSelfVerification(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * The ID of the other device that is participating in this
   * verification.
   * @returns {DeviceId | undefined}
   */
  get otherDeviceId() {
    const ret = wasm.verificationrequest_otherDeviceId(this.__wbg_ptr);
    return ret === 0 ? void 0 : DeviceId.__wrap(ret);
  }
  /**
   * The ID of the other user that is participating in this
   * verification request.
   * @returns {UserId}
   */
  get otherUserId() {
    const ret = wasm.verificationrequest_otherUserId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * Get our own supported verification methods that we advertised.
   *
   * Will be present only we requested the verification or if we’re
   * in the ready state.
   * @returns {VerificationMethod[] | undefined}
   */
  get ourSupportedMethods() {
    const ret = wasm.verificationrequest_ourSupportedMethods(this.__wbg_ptr);
    if (ret[3]) {
      throw takeFromExternrefTable0(ret[2]);
    }
    let v1;
    if (ret[0] !== 0) {
      v1 = [];
      let p1 = ret[0];
      p1 = p1 >>> 0;
      const view1 = getDataViewMemory0();
      for (const end1 = p1 + ret[1] * 8; p1 < end1; p1 += 8) {
        v1.push(view1.getFloat64(p1 + 0, true));
      }
      wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
    }
    return v1;
  }
  /**
   * Our own user id.
   * @returns {UserId}
   */
  get ownUserId() {
    const ret = wasm.verificationrequest_ownUserId(this.__wbg_ptr);
    return UserId.__wrap(ret);
  }
  /**
   * Get the current phase of this request.
   *
   * Returns a `VerificationRequestPhase`.
   * @returns {VerificationRequestPhase}
   */
  phase() {
    const ret = wasm.verificationrequest_phase(this.__wbg_ptr);
    return ret;
  }
  /**
   * Register a callback which will be called whenever there is an update to
   * the request.
   *
   * The `callback` is called with no parameters.
   * @param {() => Promise<void>} callback
   */
  registerChangesCallback(callback) {
    wasm.verificationrequest_registerChangesCallback(this.__wbg_ptr, callback);
  }
  /**
   * Create an event content that can be sent as a room event to
   * request verification from the other side. This should be used
   * only for verifications of other users and it should be sent to
   * a room we consider to be a DM with the other user.
   * @param {UserId} own_user_id
   * @param {DeviceId} own_device_id
   * @param {UserId} other_user_id
   * @param {VerificationMethod[]} [methods]
   * @returns {string}
   */
  static request(own_user_id, own_device_id, other_user_id, methods) {
    let deferred3_0;
    let deferred3_1;
    try {
      _assertClass(own_user_id, UserId);
      _assertClass(own_device_id, DeviceId);
      _assertClass(other_user_id, UserId);
      let ptr0 = 0, len0 = 0;
      try {
        if (!isLikeNone(methods)) {
          len0 = methods.length;
          ptr0 = wasm.__wbindgen_malloc(len0 * 8, 8) >>> 0;
          const view0 = getDataViewMemory0();
          for (let j0 = 0; j0 < len0; j0++) {
            const e0 = methods[j0];
            const p0 = ptr0 + j0 * 8;
            view0.setFloat64(p0 + 0, e0, true);
          }
        }
      } catch (e) {
        if (ptr0) wasm.__wbindgen_free(ptr0, len0 * 8, 8);
        throw e;
      }
      const ret = wasm.verificationrequest_request(own_user_id.__wbg_ptr, own_device_id.__wbg_ptr, other_user_id.__wbg_ptr, ptr0, len0);
      var ptr2 = ret[0];
      var len2 = ret[1];
      if (ret[3]) {
        ptr2 = 0;
        len2 = 0;
        throw takeFromExternrefTable0(ret[2]);
      }
      deferred3_0 = ptr2;
      deferred3_1 = len2;
      return getStringFromWasm0(ptr2, len2);
    } finally {
      wasm.__wbindgen_free(deferred3_0, deferred3_1, 1);
    }
  }
  /**
   * Get the room ID if the verification is happening inside a
   * room.
   * @returns {RoomId | undefined}
   */
  get roomId() {
    const ret = wasm.verificationrequest_roomId(this.__wbg_ptr);
    return ret === 0 ? void 0 : RoomId.__wrap(ret);
  }
  /**
   * Start a QR code verification by providing a scanned QR code
   * for this verification flow.
   * @param {QrCodeScan} data
   * @returns {Promise<Qr>}
   */
  scanQrCode(data) {
    _assertClass(data, QrCodeScan);
    const ret = wasm.verificationrequest_scanQrCode(this.__wbg_ptr, data.__wbg_ptr);
    return ret;
  }
  /**
   * Transition from this verification request into a SAS verification flow.
   *
   * Returns `Promise<[Sas, OutgoingVerificationRequest] | undefined>`
   * @returns {Promise<[Sas, OutgoingVerificationRequest] | undefined>}
   */
  startSas() {
    const ret = wasm.verificationrequest_startSas(this.__wbg_ptr);
    return ret;
  }
  /**
   * Get the supported verification methods of the other side.
   *
   * Will be present only if the other side requested the
   * verification or if we’re in the ready state.
   *
   * # Returns
   *
   * `undefined` if we do not yet know the supported methods; otherwise, an
   * array of `VerificationMethod`s.
   * @returns {VerificationMethod[] | undefined}
   */
  get theirSupportedMethods() {
    const ret = wasm.verificationrequest_theirSupportedMethods(this.__wbg_ptr);
    if (ret[3]) {
      throw takeFromExternrefTable0(ret[2]);
    }
    let v1;
    if (ret[0] !== 0) {
      v1 = [];
      let p1 = ret[0];
      p1 = p1 >>> 0;
      const view1 = getDataViewMemory0();
      for (const end1 = p1 + ret[1] * 8; p1 < end1; p1 += 8) {
        v1.push(view1.getFloat64(p1 + 0, true));
      }
      wasm.__wbindgen_free(ret[0], ret[1] * 8, 8);
    }
    return v1;
  }
  /**
   * The number of milliseconds remaining before this verification flow times
   * out.
   *
   * Returns zero if the time has already passed.
   * @returns {number}
   */
  timeRemainingMillis() {
    const ret = wasm.verificationrequest_timeRemainingMillis(this.__wbg_ptr);
    return ret;
  }
  /**
   * Has the verification flow timed out?
   * @returns {boolean}
   */
  timedOut() {
    const ret = wasm.verificationrequest_timedOut(this.__wbg_ptr);
    return ret !== 0;
  }
  /**
   * Did we initiate the verification request?
   * @returns {boolean}
   */
  weStarted() {
    const ret = wasm.verificationrequest_weStarted(this.__wbg_ptr);
    return ret !== 0;
  }
};
if (Symbol.dispose) VerificationRequest.prototype[Symbol.dispose] = VerificationRequest.prototype.free;
var VerificationRequestPhase = Object.freeze({
  /**
   * The verification request has been newly created by us.
   */
  Created: 0,
  "0": "Created",
  /**
   * The verification request was received from the other party.
   */
  Requested: 1,
  "1": "Requested",
  /**
   * The verification request is ready to start a verification flow.
   */
  Ready: 2,
  "2": "Ready",
  /**
   * The verification request has transitioned into a concrete verification
   * flow. For example it transitioned into the emoji based SAS
   * verification.
   */
  Transitioned: 3,
  "3": "Transitioned",
  /**
   * The verification flow that was started with this request has finished.
   */
  Done: 4,
  "4": "Done",
  /**
   * The verification process has been cancelled.
   */
  Cancelled: 5,
  "5": "Cancelled"
});
var Versions = class _Versions {
  static __wrap(ptr) {
    const obj = Object.create(_Versions.prototype);
    obj.__wbg_ptr = ptr;
    VersionsFinalization.register(obj, obj.__wbg_ptr, obj);
    return obj;
  }
  __destroy_into_raw() {
    const ptr = this.__wbg_ptr;
    this.__wbg_ptr = 0;
    VersionsFinalization.unregister(this);
    return ptr;
  }
  free() {
    const ptr = this.__destroy_into_raw();
    wasm.__wbg_versions_free(ptr, 0);
  }
  /**
   * The build-time output of the `git describe` command of the source tree
   * of crate.
   * @returns {string}
   */
  get git_description() {
    const ret = wasm.__wbg_get_versions_git_description(this.__wbg_ptr);
    return ret;
  }
  /**
   * The Git commit hash of the crate's source tree at build time.
   * @returns {string}
   */
  get git_sha() {
    const ret = wasm.__wbg_get_versions_git_sha(this.__wbg_ptr);
    return ret;
  }
  /**
   * The version of the matrix-sdk-crypto crate.
   * @returns {string}
   */
  get matrix_sdk_crypto() {
    const ret = wasm.__wbg_get_versions_matrix_sdk_crypto(this.__wbg_ptr);
    return ret;
  }
  /**
   * The version of the vodozemac crate.
   * @returns {string}
   */
  get vodozemac() {
    const ret = wasm.__wbg_get_versions_vodozemac(this.__wbg_ptr);
    return ret;
  }
};
if (Symbol.dispose) Versions.prototype[Symbol.dispose] = Versions.prototype.free;
function getVersions() {
  const ret = wasm.getVersions();
  return Versions.__wrap(ret);
}
function start() {
  wasm.start();
}
function __wbg_Error_208446807d0d1e30(arg0, arg1) {
  const ret = Error(getStringFromWasm0(arg0, arg1));
  return ret;
}
function __wbg_Number_ff192a72a0dcdf6d(arg0) {
  const ret = Number(arg0);
  return ret;
}
function __wbg_String_8564e559799eccda(arg0, arg1) {
  const ret = String(arg1);
  const ptr1 = passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
  const len1 = WASM_VECTOR_LEN;
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 1, len1, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, ptr1, true);
}
function __wbg_Window_07fa34a29239c63c(arg0) {
  const ret = arg0.Window;
  return ret;
}
function __wbg_WorkerGlobalScope_90e4165658dde35e(arg0) {
  const ret = arg0.WorkerGlobalScope;
  return ret;
}
function __wbg___wbindgen_bigint_get_as_i64_11da4b52cd0aedef(arg0, arg1) {
  const v = arg1;
  const ret = typeof v === "bigint" ? v : void 0;
  getDataViewMemory0().setBigInt64((arg0 >>> 0) + 8 * 1, isLikeNone(ret) ? BigInt(0) : ret, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, !isLikeNone(ret), true);
}
function __wbg___wbindgen_boolean_get_4f1baf9a00be3c74(arg0) {
  const v = arg0;
  const ret = typeof v === "boolean" ? v : void 0;
  return isLikeNone(ret) ? 16777215 : ret ? 1 : 0;
}
function __wbg___wbindgen_debug_string_f249a2a76caa9a55(arg0, arg1) {
  const ret = debugString(arg1);
  const ptr1 = passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
  const len1 = WASM_VECTOR_LEN;
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 1, len1, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, ptr1, true);
}
function __wbg___wbindgen_in_3f58a9d3b3a7eed2(arg0, arg1) {
  const ret = arg0 in arg1;
  return ret;
}
function __wbg___wbindgen_is_bigint_5fa10641e039d3ef(arg0) {
  const ret = typeof arg0 === "bigint";
  return ret;
}
function __wbg___wbindgen_is_function_741ff2bb612836f5(arg0) {
  const ret = typeof arg0 === "function";
  return ret;
}
function __wbg___wbindgen_is_null_c22311b1cc228e3a(arg0) {
  const ret = arg0 === null;
  return ret;
}
function __wbg___wbindgen_is_object_8b968c3ab8e96595(arg0) {
  const val = arg0;
  const ret = typeof val === "object" && val !== null;
  return ret;
}
function __wbg___wbindgen_is_string_fc456fee5d3317de(arg0) {
  const ret = typeof arg0 === "string";
  return ret;
}
function __wbg___wbindgen_is_undefined_be5b34249ff1fc15(arg0) {
  const ret = arg0 === void 0;
  return ret;
}
function __wbg___wbindgen_jsval_eq_38d7bfbe4cc84039(arg0, arg1) {
  const ret = arg0 === arg1;
  return ret;
}
function __wbg___wbindgen_jsval_loose_eq_b2f214e2e4b30e36(arg0, arg1) {
  const ret = arg0 == arg1;
  return ret;
}
function __wbg___wbindgen_number_get_934b640d0889af78(arg0, arg1) {
  const obj = arg1;
  const ret = typeof obj === "number" ? obj : void 0;
  getDataViewMemory0().setFloat64((arg0 >>> 0) + 8 * 1, isLikeNone(ret) ? 0 : ret, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, !isLikeNone(ret), true);
}
function __wbg___wbindgen_string_get_7ce8eee7fd327545(arg0, arg1) {
  const obj = arg1;
  const ret = typeof obj === "string" ? obj : void 0;
  var ptr1 = isLikeNone(ret) ? 0 : passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
  var len1 = WASM_VECTOR_LEN;
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 1, len1, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, ptr1, true);
}
function __wbg___wbindgen_throw_4c88d8bf264fd984(arg0, arg1) {
  throw new Error(getStringFromWasm0(arg0, arg1));
}
function __wbg__wbg_cb_unref_09736879a3f67559(arg0) {
  arg0._wbg_cb_unref();
}
function __wbg_abort_75a93bc755ef5425() {
  return handleError(function(arg0) {
    arg0.abort();
  }, arguments);
}
function __wbg_add_7e9bd3b787a1cfb0(arg0, arg1) {
  const ret = arg0.add(arg1);
  return ret;
}
function __wbg_add_c133d31369f0ece2() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.add(arg1, arg2);
    return ret;
  }, arguments);
}
function __wbg_at_3e5065dbded96e2e(arg0, arg1) {
  const ret = arg0.at(arg1);
  return ret;
}
function __wbg_backupkeys_new(arg0) {
  const ret = BackupKeys.__wrap(arg0);
  return ret;
}
function __wbg_bound_342c3f3a09345adb() {
  return handleError(function(arg0, arg1, arg2, arg3) {
    const ret = IDBKeyRange.bound(arg0, arg1, arg2 !== 0, arg3 !== 0);
    return ret;
  }, arguments);
}
function __wbg_call_275b78b3b6520b92() {
  return handleError(function(arg0, arg1, arg2, arg3, arg4) {
    const ret = arg0.call(arg1, arg2, arg3, arg4);
    return ret;
  }, arguments);
}
function __wbg_call_40b008ba32f73991() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.call(arg1);
    return ret;
  }, arguments);
}
function __wbg_call_a410eb4b59ed5965() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.call(arg1, arg2);
    return ret;
  }, arguments);
}
function __wbg_call_fc92fee6137d452d() {
  return handleError(function(arg0, arg1, arg2, arg3) {
    const ret = arg0.call(arg1, arg2, arg3);
    return ret;
  }, arguments);
}
function __wbg_clearTimeout_3629d6209dfcc46e(arg0) {
  const ret = clearTimeout(arg0);
  return ret;
}
function __wbg_clear_507b74bbfa06114d() {
  return handleError(function(arg0) {
    const ret = arg0.clear();
    return ret;
  }, arguments);
}
function __wbg_close_70d38255291ae4c8(arg0) {
  arg0.close();
}
function __wbg_code_5e0bc002c38697e5(arg0) {
  const ret = arg0.code;
  return ret;
}
function __wbg_commit_ab1840683155284a() {
  return handleError(function(arg0) {
    arg0.commit();
  }, arguments);
}
function __wbg_continue_f3fd6e38b5fffdad() {
  return handleError(function(arg0) {
    arg0.continue();
  }, arguments);
}
function __wbg_count_055123cf8c14abbd() {
  return handleError(function(arg0) {
    const ret = arg0.count();
    return ret;
  }, arguments);
}
function __wbg_count_e2319028fdda4bd5() {
  return handleError(function(arg0) {
    const ret = arg0.count();
    return ret;
  }, arguments);
}
function __wbg_createIndex_40dc5bd2e5a23975() {
  return handleError(function(arg0, arg1, arg2, arg3, arg4) {
    const ret = arg0.createIndex(getStringFromWasm0(arg1, arg2), arg3, arg4);
    return ret;
  }, arguments);
}
function __wbg_createIndex_b013acc42b756c6b() {
  return handleError(function(arg0, arg1, arg2, arg3) {
    const ret = arg0.createIndex(getStringFromWasm0(arg1, arg2), arg3);
    return ret;
  }, arguments);
}
function __wbg_createObjectStore_f7cf854ebb8a2b7f() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.createObjectStore(getStringFromWasm0(arg1, arg2));
    return ret;
  }, arguments);
}
function __wbg_crosssigningbootstraprequests_new(arg0) {
  const ret = CrossSigningBootstrapRequests.__wrap(arg0);
  return ret;
}
function __wbg_crosssigningkeyexport_new(arg0) {
  const ret = CrossSigningKeyExport.__wrap(arg0);
  return ret;
}
function __wbg_crosssigningstatus_new(arg0) {
  const ret = CrossSigningStatus.__wrap(arg0);
  return ret;
}
function __wbg_crypto_23f565a907d30078(arg0) {
  const ret = arg0.crypto;
  return ret;
}
function __wbg_debug_29e5044b8c3730bb(arg0) {
  console.debug(arg0);
}
function __wbg_debug_2c140c53c812db8c(arg0, arg1) {
  arg0.debug(arg1);
}
function __wbg_decryptedroomevent_new(arg0) {
  const ret = DecryptedRoomEvent.__wrap(arg0);
  return ret;
}
function __wbg_decryptedtodeviceevent_new(arg0) {
  const ret = DecryptedToDeviceEvent.__wrap(arg0);
  return ret;
}
function __wbg_dehydrateddevice_new(arg0) {
  const ret = DehydratedDevice.__wrap(arg0);
  return ret;
}
function __wbg_dehydrateddevicekey_new(arg0) {
  const ret = DehydratedDeviceKey.__wrap(arg0);
  return ret;
}
function __wbg_deleteObjectStore_e6e047655c2a2021() {
  return handleError(function(arg0, arg1, arg2) {
    arg0.deleteObjectStore(getStringFromWasm0(arg1, arg2));
  }, arguments);
}
function __wbg_delete_6fb8a5a31e020bfb() {
  return handleError(function(arg0) {
    const ret = arg0.delete();
    return ret;
  }, arguments);
}
function __wbg_delete_a1677b105dc0626e() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.delete(arg1);
    return ret;
  }, arguments);
}
function __wbg_device_new(arg0) {
  const ret = Device.__wrap(arg0);
  return ret;
}
function __wbg_deviceid_new(arg0) {
  const ret = DeviceId.__wrap(arg0);
  return ret;
}
function __wbg_devicekey_new(arg0) {
  const ret = DeviceKey.__wrap(arg0);
  return ret;
}
function __wbg_devicekeyid_new(arg0) {
  const ret = DeviceKeyId.__wrap(arg0);
  return ret;
}
function __wbg_done_57e08d0be6e30c02(arg0) {
  const ret = arg0.done;
  return ret;
}
function __wbg_emoji_new(arg0) {
  const ret = Emoji.__wrap(arg0);
  return ret;
}
function __wbg_encryptedattachment_new(arg0) {
  const ret = EncryptedAttachment.__wrap(arg0);
  return ret;
}
function __wbg_encryptioninfo_new(arg0) {
  const ret = EncryptionInfo.__wrap(arg0);
  return ret;
}
function __wbg_entries_54196278ac45dd71(arg0) {
  const ret = arg0.entries();
  return ret;
}
function __wbg_entries_7bb1459bd9b5c2b9(arg0) {
  const ret = Object.entries(arg0);
  return ret;
}
function __wbg_error_029b9735617abe23() {
  return handleError(function(arg0) {
    const ret = arg0.error;
    return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
  }, arguments);
}
function __wbg_error_757e9472f8410341(arg0, arg1) {
  let deferred0_0;
  let deferred0_1;
  try {
    deferred0_0 = arg0;
    deferred0_1 = arg1;
    console.error(getStringFromWasm0(arg0, arg1));
  } finally {
    wasm.__wbindgen_free(deferred0_0, deferred0_1, 1);
  }
}
function __wbg_error_d1fc0193610e0e39(arg0) {
  console.error(arg0);
}
function __wbg_error_f3117e880388aeb3(arg0, arg1) {
  arg0.error(arg1);
}
function __wbg_from_eac91875c8a5ffa4(arg0) {
  const ret = Array.from(arg0);
  return ret;
}
function __wbg_getAllKeys_60c555bbca75b952() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.getAllKeys(arg1);
    return ret;
  }, arguments);
}
function __wbg_getAllKeys_f22cbedeec86b411() {
  return handleError(function(arg0) {
    const ret = arg0.getAllKeys();
    return ret;
  }, arguments);
}
function __wbg_getAll_7c588d26e2a82148() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.getAll(arg1);
    return ret;
  }, arguments);
}
function __wbg_getAll_a796ae61defb3c7f() {
  return handleError(function(arg0) {
    const ret = arg0.getAll();
    return ret;
  }, arguments);
}
function __wbg_getAll_c05b5d2b3a6c4683() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.getAll(arg1, arg2 >>> 0);
    return ret;
  }, arguments);
}
function __wbg_getAll_fd2f81391609135a() {
  return handleError(function(arg0) {
    const ret = arg0.getAll();
    return ret;
  }, arguments);
}
function __wbg_getRandomValues_19b7c67932c07470() {
  return handleError(function(arg0, arg1) {
    globalThis.crypto.getRandomValues(getArrayU8FromWasm0(arg0, arg1));
  }, arguments);
}
function __wbg_getRandomValues_8b6f1f663e6f188d() {
  return handleError(function(arg0, arg1) {
    globalThis.crypto.getRandomValues(getArrayU8FromWasm0(arg0, arg1));
  }, arguments);
}
function __wbg_getRandomValues_d2908e0b99612b91() {
  return handleError(function(arg0, arg1) {
    arg0.getRandomValues(arg1);
  }, arguments);
}
function __wbg_getTime_edc91481cbc4cd78(arg0) {
  const ret = arg0.getTime();
  return ret;
}
function __wbg_get_2080c49015e35254() {
  return handleError(function(arg0, arg1) {
    const ret = Reflect.get(arg0, arg1);
    return ret;
  }, arguments);
}
function __wbg_get_3e7d0feae205d645() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.get(arg1);
    return ret;
  }, arguments);
}
function __wbg_get_4fb2239603ad3127() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.get(arg1);
    return ret;
  }, arguments);
}
function __wbg_get_635eea311fa1a291() {
  return handleError(function(arg0, arg1) {
    const ret = Reflect.get(arg0, arg1);
    return ret;
  }, arguments);
}
function __wbg_get_d7176cfb76d71114(arg0, arg1) {
  const ret = arg0[arg1 >>> 0];
  return ret;
}
function __wbg_get_unchecked_e6325ad374eff861(arg0, arg1) {
  const ret = arg0[arg1 >>> 0];
  return ret;
}
function __wbg_get_with_ref_key_fc601247060b7204(arg0, arg1) {
  const ret = arg0[arg1];
  return ret;
}
function __wbg_global_8aaedc2216e5560c(arg0) {
  const ret = arg0.global;
  return ret;
}
function __wbg_inboundgroupsession_new(arg0) {
  const ret = InboundGroupSession.__wrap(arg0);
  return ret;
}
function __wbg_index_2e86e1bb441793d5() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.index(getStringFromWasm0(arg1, arg2));
    return ret;
  }, arguments);
}
function __wbg_indexedDB_1b567955abab7bb0() {
  return handleError(function(arg0) {
    const ret = arg0.indexedDB;
    return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
  }, arguments);
}
function __wbg_indexedDB_26307da63b55488b() {
  return handleError(function(arg0) {
    const ret = arg0.indexedDB;
    return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
  }, arguments);
}
function __wbg_indexedDB_63767c680dadc9a7() {
  return handleError(function(arg0) {
    const ret = arg0.indexedDB;
    return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
  }, arguments);
}
function __wbg_info_a02f699f5146f019(arg0, arg1) {
  arg0.info(arg1);
}
function __wbg_info_ef9e889444913d2f(arg0) {
  console.info(arg0);
}
function __wbg_instanceof_ArrayBuffer_12cdaa4161423e6b(arg0) {
  let result;
  try {
    result = arg0 instanceof ArrayBuffer;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_CursorSys_c7c8e78d3fc80edb(arg0) {
  let result;
  try {
    result = arg0 instanceof IDBCursorWithValue;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_DomException_b0152473e22fa2bf(arg0) {
  let result;
  try {
    result = arg0 instanceof DOMException;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_Error_74e3cca0c4a69161(arg0) {
  let result;
  try {
    result = arg0 instanceof Error;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_IdbCursor_3ce1d10ae0ff0d98(arg0) {
  let result;
  try {
    result = arg0 instanceof IDBCursor;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_IdbDatabase_3fd78b576d374c8e(arg0) {
  let result;
  try {
    result = arg0 instanceof IDBDatabase;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_IdbOpenDbRequest_302eb3a40ed4cc32(arg0) {
  let result;
  try {
    result = arg0 instanceof IDBOpenDBRequest;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_IdbRequest_b569d50ff3c32e39(arg0) {
  let result;
  try {
    result = arg0 instanceof IDBRequest;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_Map_0b4fc8b62e73f163(arg0) {
  let result;
  try {
    result = arg0 instanceof Map;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_Promise_59148c6049d0e3a0(arg0) {
  let result;
  try {
    result = arg0 instanceof Promise;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_instanceof_Uint8Array_d7aeb0dcb3108fea(arg0) {
  let result;
  try {
    result = arg0 instanceof Uint8Array;
  } catch (_) {
    result = false;
  }
  const ret = result;
  return ret;
}
function __wbg_invalidtodeviceevent_new(arg0) {
  const ret = InvalidToDeviceEvent.__wrap(arg0);
  return ret;
}
function __wbg_isArray_181eee9e42397260(arg0) {
  const ret = Array.isArray(arg0);
  return ret;
}
function __wbg_isArray_bcf1376d0d732d08(arg0) {
  const ret = Array.isArray(arg0);
  return ret;
}
function __wbg_isSafeInteger_1a35ba4d31e71d38(arg0) {
  const ret = Number.isSafeInteger(arg0);
  return ret;
}
function __wbg_item_36ddcb6117fb7532(arg0, arg1, arg2) {
  const ret = arg1.item(arg2 >>> 0);
  var ptr1 = isLikeNone(ret) ? 0 : passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
  var len1 = WASM_VECTOR_LEN;
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 1, len1, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, ptr1, true);
}
function __wbg_iterator_e4c5e8f68ada7b58() {
  const ret = Symbol.iterator;
  return ret;
}
function __wbg_key_6e6cd11010a229d7() {
  return handleError(function(arg0) {
    const ret = arg0.key;
    return ret;
  }, arguments);
}
function __wbg_keysbackuprequest_new(arg0) {
  const ret = KeysBackupRequest.__wrap(arg0);
  return ret;
}
function __wbg_keysclaimrequest_new(arg0) {
  const ret = KeysClaimRequest.__wrap(arg0);
  return ret;
}
function __wbg_keysqueryrequest_new(arg0) {
  const ret = KeysQueryRequest.__wrap(arg0);
  return ret;
}
function __wbg_keysuploadrequest_new(arg0) {
  const ret = KeysUploadRequest.__wrap(arg0);
  return ret;
}
function __wbg_length_186163212ffe79c3(arg0) {
  const ret = arg0.length;
  return ret;
}
function __wbg_length_1e6e6766bd656de2(arg0) {
  const ret = arg0.length;
  return ret;
}
function __wbg_length_b03a0fabb109b1e9(arg0) {
  const ret = arg0.length;
  return ret;
}
function __wbg_lowerBound_1d3efa163ac6dcce() {
  return handleError(function(arg0, arg1) {
    const ret = IDBKeyRange.lowerBound(arg0, arg1 !== 0);
    return ret;
  }, arguments);
}
function __wbg_maybesignature_new(arg0) {
  const ret = MaybeSignature.__wrap(arg0);
  return ret;
}
function __wbg_megolmdecryptionerror_new(arg0) {
  const ret = MegolmDecryptionError.__wrap(arg0);
  return ret;
}
function __wbg_message_43d8c8f1d543a349(arg0) {
  const ret = arg0.message;
  return ret;
}
function __wbg_message_fc58bc095885b5e5(arg0, arg1) {
  const ret = arg1.message;
  const ptr1 = passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
  const len1 = WASM_VECTOR_LEN;
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 1, len1, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, ptr1, true);
}
function __wbg_msCrypto_d5f06fad6bf1409b(arg0) {
  const ret = arg0.msCrypto;
  return ret;
}
function __wbg_name_7d5a865f2ff82e44(arg0, arg1) {
  const ret = arg1.name;
  const ptr1 = passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
  const len1 = WASM_VECTOR_LEN;
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 1, len1, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, ptr1, true);
}
function __wbg_new_13de428334042d26(arg0) {
  const ret = new Uint8Array(arg0);
  return ret;
}
function __wbg_new_37eb45aaf5eeb820() {
  const ret = new Array();
  return ret;
}
function __wbg_new_3e95cd7386bb9a6c(arg0) {
  const ret = new Date(arg0);
  return ret;
}
function __wbg_new_605dcf5f05f590ff(arg0) {
  const ret = new Set(arg0);
  return ret;
}
function __wbg_new_7075786089b89c5e() {
  const ret = /* @__PURE__ */ new Map();
  return ret;
}
function __wbg_new_787b9fb330d55d78(arg0, arg1) {
  const ret = new Error(getStringFromWasm0(arg0, arg1));
  return ret;
}
function __wbg_new_ba40181b3f24ac80(arg0, arg1) {
  try {
    var state0 = { a: arg0, b: arg1 };
    var cb0 = (arg02, arg12) => {
      const a = state0.a;
      state0.a = 0;
      try {
        return wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined_______true_(a, state0.b, arg02, arg12);
      } finally {
        state0.a = a;
      }
    };
    const ret = new Promise(cb0);
    return ret;
  } finally {
    state0.a = 0;
  }
}
function __wbg_new_bb74001155cb8ca8() {
  const ret = new Error();
  return ret;
}
function __wbg_new_cd4348290afae586() {
  const ret = new Object();
  return ret;
}
function __wbg_new_from_slice_b8daf545a41c6aa0(arg0, arg1) {
  const ret = new Uint8Array(getArrayU8FromWasm0(arg0, arg1));
  return ret;
}
function __wbg_new_typed_e09da9dae6ee5935(arg0, arg1) {
  try {
    var state0 = { a: arg0, b: arg1 };
    var cb0 = (arg02, arg12) => {
      const a = state0.a;
      state0.a = 0;
      try {
        return wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined_______true_(a, state0.b, arg02, arg12);
      } finally {
        state0.a = a;
      }
    };
    const ret = new Promise(cb0);
    return ret;
  } finally {
    state0.a = 0;
  }
}
function __wbg_new_with_length_01b143a7e5dd5a3e(arg0) {
  const ret = new Uint8Array(arg0 >>> 0);
  return ret;
}
function __wbg_new_with_length_24161050e5bc0bf4(arg0) {
  const ret = new Uint8ClampedArray(arg0 >>> 0);
  return ret;
}
function __wbg_next_178c1651c11432b3(arg0) {
  const ret = arg0.next;
  return ret;
}
function __wbg_next_af5ac6a08bb0a717() {
  return handleError(function(arg0) {
    const ret = arg0.next();
    return ret;
  }, arguments);
}
function __wbg_node_86166ff8ce1f2002(arg0) {
  const ret = arg0.node;
  return ret;
}
function __wbg_now_463ac581d2fc7ea3() {
  const ret = Date.now();
  return ret;
}
function __wbg_now_e7c6795a7f81e10f(arg0) {
  const ret = arg0.now();
  return ret;
}
function __wbg_objectStoreNames_2b913d9b7111553d(arg0) {
  const ret = arg0.objectStoreNames;
  return ret;
}
function __wbg_objectStore_a2b5ae038954c7ba() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.objectStore(getStringFromWasm0(arg1, arg2));
    return ret;
  }, arguments);
}
function __wbg_oldVersion_c9664e93ad7fc373(arg0) {
  const ret = arg0.oldVersion;
  return ret;
}
function __wbg_olmmachine_new(arg0) {
  const ret = OlmMachine.__wrap(arg0);
  return ret;
}
function __wbg_openCursor_38116078b165e7e2() {
  return handleError(function(arg0) {
    const ret = arg0.openCursor();
    return ret;
  }, arguments);
}
function __wbg_openCursor_51d29a845db79e58() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.openCursor(arg1);
    return ret;
  }, arguments);
}
function __wbg_openCursor_e4d631a4d47979df() {
  return handleError(function(arg0) {
    const ret = arg0.openCursor();
    return ret;
  }, arguments);
}
function __wbg_open_0b7832f51fde5a5f() {
  return handleError(function(arg0, arg1, arg2, arg3) {
    const ret = arg0.open(getStringFromWasm0(arg1, arg2), arg3 >>> 0);
    return ret;
  }, arguments);
}
function __wbg_open_76c6f562f13bdcfd() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.open(getStringFromWasm0(arg1, arg2));
    return ret;
  }, arguments);
}
function __wbg_otheruseridentity_new(arg0) {
  const ret = OtherUserIdentity.__wrap(arg0);
  return ret;
}
function __wbg_ownuseridentity_new(arg0) {
  const ret = OwnUserIdentity.__wrap(arg0);
  return ret;
}
function __wbg_parse_c3f72b5a24f83c01() {
  return handleError(function(arg0, arg1) {
    const ret = JSON.parse(getStringFromWasm0(arg0, arg1));
    return ret;
  }, arguments);
}
function __wbg_performance_7e4e4494fdc9d07a(arg0) {
  const ret = arg0.performance;
  return ret;
}
function __wbg_pickledinboundgroupsession_unwrap(arg0) {
  const ret = PickledInboundGroupSession.__unwrap(arg0);
  return ret;
}
function __wbg_pickledsession_unwrap(arg0) {
  const ret = PickledSession.__unwrap(arg0);
  return ret;
}
function __wbg_plaintexttodeviceevent_new(arg0) {
  const ret = PlainTextToDeviceEvent.__wrap(arg0);
  return ret;
}
function __wbg_process_91f425a63f58e399(arg0) {
  const ret = arg0.process;
  return ret;
}
function __wbg_prototypesetcall_13162965d1fe7aa3(arg0, arg1, arg2) {
  Uint8Array.prototype.set.call(getArrayU8FromWasm0(arg0, arg1), arg2);
}
function __wbg_prototypesetcall_e760fe902661189e(arg0, arg1, arg2) {
  Uint8ClampedArray.prototype.set.call(getArrayU8FromWasm0(arg0, arg1), arg2);
}
function __wbg_push_c9f4893fc209f768(arg0, arg1) {
  const ret = arg0.push(arg1);
  return ret;
}
function __wbg_put_45e63ad2e48de8d7() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.put(arg1, arg2);
    return ret;
  }, arguments);
}
function __wbg_putdehydrateddevicerequest_new(arg0) {
  const ret = PutDehydratedDeviceRequest.__wrap(arg0);
  return ret;
}
function __wbg_qr_new(arg0) {
  const ret = Qr.__wrap(arg0);
  return ret;
}
function __wbg_queueMicrotask_1e8503a8a690f0a3(arg0) {
  const ret = arg0.queueMicrotask;
  return ret;
}
function __wbg_queueMicrotask_4a1a4d8dd332373b(arg0) {
  queueMicrotask(arg0);
}
function __wbg_randomFillSync_34b023059e3363de() {
  return handleError(function(arg0, arg1) {
    arg0.randomFillSync(arg1);
  }, arguments);
}
function __wbg_readyState_b4dcdb879aa432f4(arg0) {
  const ret = arg0.readyState;
  return (__wbindgen_enum_IdbRequestReadyState.indexOf(ret) + 1 || 3) - 1;
}
function __wbg_rehydrateddevice_new(arg0) {
  const ret = RehydratedDevice.__wrap(arg0);
  return ret;
}
function __wbg_request_381b2b1ec16a3abd(arg0) {
  const ret = arg0.request;
  return ret;
}
function __wbg_request_85a1c5877f6db719(arg0) {
  const ret = arg0.request;
  return ret;
}
function __wbg_require_9a7d8cc2e1d275c0() {
  return handleError(function() {
    const ret = module.require;
    return ret;
  }, arguments);
}
function __wbg_resolve_dbf78ab4942478b0(arg0) {
  const ret = Promise.resolve(arg0);
  return ret;
}
function __wbg_result_11a492b710594c52() {
  return handleError(function(arg0) {
    const ret = arg0.result;
    return ret;
  }, arguments);
}
function __wbg_roomid_unwrap(arg0) {
  const ret = RoomId.__unwrap(arg0);
  return ret;
}
function __wbg_roomkeycounts_new(arg0) {
  const ret = RoomKeyCounts.__wrap(arg0);
  return ret;
}
function __wbg_roomkeyimportresult_new(arg0) {
  const ret = RoomKeyImportResult.__wrap(arg0);
  return ret;
}
function __wbg_roomkeyinfo_new(arg0) {
  const ret = RoomKeyInfo.__wrap(arg0);
  return ret;
}
function __wbg_roomkeywithheldinfo_new(arg0) {
  const ret = RoomKeyWithheldInfo.__wrap(arg0);
  return ret;
}
function __wbg_roommessagerequest_new(arg0) {
  const ret = RoomMessageRequest.__wrap(arg0);
  return ret;
}
function __wbg_roompendingkeybundledetails_new(arg0) {
  const ret = RoomPendingKeyBundleDetails.__wrap(arg0);
  return ret;
}
function __wbg_roomsettings_new(arg0) {
  const ret = RoomSettings.__wrap(arg0);
  return ret;
}
function __wbg_sas_new(arg0) {
  const ret = Sas.__wrap(arg0);
  return ret;
}
function __wbg_secretsbundle_new(arg0) {
  const ret = SecretsBundle.__wrap(arg0);
  return ret;
}
function __wbg_setTimeout_fbd69c6576710fc6() {
  return handleError(function(arg0, arg1) {
    const ret = setTimeout(arg0, arg1);
    return ret;
  }, arguments);
}
function __wbg_set_73c19cb1874a7da4(arg0, arg1, arg2) {
  arg0.set(getArrayU8FromWasm0(arg1, arg2));
}
function __wbg_set_8282f7e0d2d01336(arg0, arg1, arg2) {
  const ret = arg0.set(arg1, arg2);
  return ret;
}
function __wbg_set_d2d33b52458e984a(arg0, arg1, arg2) {
  arg0[arg1 >>> 0] = arg2;
}
function __wbg_set_e4b9a833d288759a(arg0, arg1, arg2) {
  arg0[arg1] = arg2;
}
function __wbg_set_onabort_7ebb01d240653002(arg0, arg1) {
  arg0.onabort = arg1;
}
function __wbg_set_oncomplete_0d4e18f44844f3be(arg0, arg1) {
  arg0.oncomplete = arg1;
}
function __wbg_set_onerror_01c46f9c43941951(arg0, arg1) {
  arg0.onerror = arg1;
}
function __wbg_set_onerror_d0d22f3fd04b6cdf(arg0, arg1) {
  arg0.onerror = arg1;
}
function __wbg_set_onsuccess_8fa3ed2b93e36cae(arg0, arg1) {
  arg0.onsuccess = arg1;
}
function __wbg_set_onupgradeneeded_e977e06888863122(arg0, arg1) {
  arg0.onupgradeneeded = arg1;
}
function __wbg_set_unique_159bd0de51da86c3(arg0, arg1) {
  arg0.unique = arg1 !== 0;
}
function __wbg_signatures_new(arg0) {
  const ret = Signatures.__wrap(arg0);
  return ret;
}
function __wbg_signatureuploadrequest_new(arg0) {
  const ret = SignatureUploadRequest.__wrap(arg0);
  return ret;
}
function __wbg_signatureverification_new(arg0) {
  const ret = SignatureVerification.__wrap(arg0);
  return ret;
}
function __wbg_stack_575c4e0918581b9c(arg0, arg1) {
  const ret = arg1.stack;
  const ptr1 = passStringToWasm0(ret, wasm.__wbindgen_malloc, wasm.__wbindgen_realloc);
  const len1 = WASM_VECTOR_LEN;
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 1, len1, true);
  getDataViewMemory0().setInt32((arg0 >>> 0) + 4 * 0, ptr1, true);
}
function __wbg_static_accessor_GLOBAL_THIS_003ee833af9699fc() {
  const ret = typeof globalThis === "undefined" ? void 0 : globalThis;
  return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
}
function __wbg_static_accessor_GLOBAL_e4293fb22cbe77da() {
  const ret = typeof global === "undefined" ? void 0 : global;
  return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
}
function __wbg_static_accessor_SELF_53bb20457401453d() {
  const ret = typeof self === "undefined" ? void 0 : self;
  return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
}
function __wbg_static_accessor_WINDOW_b5e0810bfecb7feb() {
  const ret = typeof window === "undefined" ? void 0 : window;
  return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
}
function __wbg_storedroomkeybundledata_new(arg0) {
  const ret = StoredRoomKeyBundleData.__wrap(arg0);
  return ret;
}
function __wbg_storehandle_new(arg0) {
  const ret = StoreHandle.__wrap(arg0);
  return ret;
}
function __wbg_stringify_0a0fbf2ef722380a() {
  return handleError(function(arg0) {
    const ret = JSON.stringify(arg0);
    return ret;
  }, arguments);
}
function __wbg_subarray_58f388a9247ac0bb(arg0, arg1, arg2) {
  const ret = arg0.subarray(arg1 >>> 0, arg2 >>> 0);
  return ret;
}
function __wbg_target_e5cd9c7aa87dd8df(arg0) {
  const ret = arg0.target;
  return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
}
function __wbg_then_656f253a5dd7d8ea(arg0, arg1, arg2) {
  const ret = arg0.then(arg1, arg2);
  return ret;
}
function __wbg_then_e3f7f2d365708be8(arg0, arg1) {
  const ret = arg0.then(arg1);
  return ret;
}
function __wbg_toString_55ffdf586349746b(arg0) {
  const ret = arg0.toString();
  return ret;
}
function __wbg_todevicerequest_new(arg0) {
  const ret = ToDeviceRequest.__wrap(arg0);
  return ret;
}
function __wbg_transaction_a26f26d9d5badcda(arg0) {
  const ret = arg0.transaction;
  return isLikeNone(ret) ? 0 : addToExternrefTable0(ret);
}
function __wbg_transaction_a33b157a857a5e54() {
  return handleError(function(arg0, arg1, arg2) {
    const ret = arg0.transaction(arg1, __wbindgen_enum_IdbTransactionMode[arg2]);
    return ret;
  }, arguments);
}
function __wbg_transaction_f9e5d72d1bce352d() {
  return handleError(function(arg0, arg1, arg2, arg3) {
    const ret = arg0.transaction(getStringFromWasm0(arg1, arg2), __wbindgen_enum_IdbTransactionMode[arg3]);
    return ret;
  }, arguments);
}
function __wbg_transaction_fb5a16687a15ecec(arg0) {
  const ret = arg0.transaction;
  return ret;
}
function __wbg_update_ac07597f57f87fcf() {
  return handleError(function(arg0, arg1) {
    const ret = arg0.update(arg1);
    return ret;
  }, arguments);
}
function __wbg_upperBound_6d2c4c5ea226343c() {
  return handleError(function(arg0, arg1) {
    const ret = IDBKeyRange.upperBound(arg0, arg1 !== 0);
    return ret;
  }, arguments);
}
function __wbg_userdevices_new(arg0) {
  const ret = UserDevices.__wrap(arg0);
  return ret;
}
function __wbg_userid_new(arg0) {
  const ret = UserId.__wrap(arg0);
  return ret;
}
function __wbg_userid_unwrap(arg0) {
  const ret = UserId.__unwrap(arg0);
  return ret;
}
function __wbg_utdtodeviceevent_new(arg0) {
  const ret = UTDToDeviceEvent.__wrap(arg0);
  return ret;
}
function __wbg_value_e0f328965e184931(arg0) {
  const ret = arg0.value;
  return ret;
}
function __wbg_value_fee1bb7efea77e71() {
  return handleError(function(arg0) {
    const ret = arg0.value;
    return ret;
  }, arguments);
}
function __wbg_values_77c8584c0b5a33f5(arg0) {
  const ret = arg0.values();
  return ret;
}
function __wbg_verificationrequest_new(arg0) {
  const ret = VerificationRequest.__wrap(arg0);
  return ret;
}
function __wbg_version_81e41cb5f0fb67a4(arg0) {
  const ret = arg0.version;
  return ret;
}
function __wbg_versions_6e128a981b0df859(arg0) {
  const ret = arg0.versions;
  return ret;
}
function __wbg_warn_228ff2257384d295(arg0) {
  console.warn(arg0);
}
function __wbg_warn_3418d951bf7618d2(arg0, arg1) {
  arg0.warn(arg1);
}
function __wbindgen_generic_0000000000000001(arg0, arg1) {
  const ret = makeMutClosure(arg0, arg1, wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___wasm_bindgen_471821d1ce0fb6e9___JsValue__core_37ee0ce0c4cd57d5___result__Result_____wasm_bindgen_471821d1ce0fb6e9___JsError___true_);
  return ret;
}
function __wbindgen_generic_0000000000000002(arg0, arg1) {
  const ret = makeMutClosure(arg0, arg1, wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___web_sys_f6f2999eab067180___features__gen_Event__Event______true_);
  return ret;
}
function __wbindgen_generic_0000000000000003(arg0, arg1) {
  const ret = makeMutClosure(arg0, arg1, wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___web_sys_f6f2999eab067180___features__gen_IdbVersionChangeEvent__IdbVersionChangeEvent__core_37ee0ce0c4cd57d5___result__Result_____wasm_bindgen_471821d1ce0fb6e9___JsValue___true_);
  return ret;
}
function __wbindgen_generic_0000000000000004(arg0, arg1) {
  const ret = makeMutClosure(arg0, arg1, wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke_______true_);
  return ret;
}
function __wbindgen_generic_0000000000000005(arg0) {
  const ret = arg0;
  return ret;
}
function __wbindgen_generic_0000000000000006(arg0) {
  const ret = arg0;
  return ret;
}
function __wbindgen_generic_0000000000000007(arg0, arg1) {
  const ret = getArrayU8FromWasm0(arg0, arg1);
  return ret;
}
function __wbindgen_generic_0000000000000008(arg0, arg1) {
  const ret = getStringFromWasm0(arg0, arg1);
  return ret;
}
function __wbindgen_generic_0000000000000009(arg0) {
  const ret = BigInt.asUintN(64, arg0);
  return ret;
}
function __wbindgen_generic_000000000000000a(arg0, arg1) {
  var v0 = getArrayJsValueFromWasm0(arg0, arg1);
  wasm.__wbindgen_free(arg0, arg1 * 4, 4);
  const ret = v0;
  return ret;
}
function __wbindgen_init_externref_table() {
  const table = wasm.__wbindgen_externrefs;
  table.set(0, void 0);
  table.set(1024, void 0);
  table.set(1025, null);
  table.set(1026, true);
  table.set(1027, false);
}
function wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke_______true_(arg0, arg1) {
  wasm.wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke_______true_(arg0, arg1);
}
function wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___web_sys_f6f2999eab067180___features__gen_Event__Event______true_(arg0, arg1, arg2) {
  wasm.wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___web_sys_f6f2999eab067180___features__gen_Event__Event______true_(arg0, arg1, arg2);
}
function wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___wasm_bindgen_471821d1ce0fb6e9___JsValue__core_37ee0ce0c4cd57d5___result__Result_____wasm_bindgen_471821d1ce0fb6e9___JsError___true_(arg0, arg1, arg2) {
  const ret = wasm.wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___wasm_bindgen_471821d1ce0fb6e9___JsValue__core_37ee0ce0c4cd57d5___result__Result_____wasm_bindgen_471821d1ce0fb6e9___JsError___true_(arg0, arg1, arg2);
  if (ret[1]) {
    throw takeFromExternrefTable0(ret[0]);
  }
}
function wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___web_sys_f6f2999eab067180___features__gen_IdbVersionChangeEvent__IdbVersionChangeEvent__core_37ee0ce0c4cd57d5___result__Result_____wasm_bindgen_471821d1ce0fb6e9___JsValue___true_(arg0, arg1, arg2) {
  const ret = wasm.wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___web_sys_f6f2999eab067180___features__gen_IdbVersionChangeEvent__IdbVersionChangeEvent__core_37ee0ce0c4cd57d5___result__Result_____wasm_bindgen_471821d1ce0fb6e9___JsValue___true_(arg0, arg1, arg2);
  if (ret[1]) {
    throw takeFromExternrefTable0(ret[0]);
  }
}
function wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined_______true_(arg0, arg1, arg2, arg3) {
  wasm.wasm_bindgen_471821d1ce0fb6e9___convert__closures_____invoke___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined___js_sys_bf61edabe08995b4___Function_fn_wasm_bindgen_471821d1ce0fb6e9___JsValue_____wasm_bindgen_471821d1ce0fb6e9___sys__Undefined_______true_(arg0, arg1, arg2, arg3);
}
var __wbindgen_enum_IdbRequestReadyState = ["pending", "done"];
var __wbindgen_enum_IdbTransactionMode = ["readonly", "readwrite", "versionchange", "readwriteflush", "cleanup"];
var AttachmentFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_attachment_free(ptr, 1));
var BackupDecryptionKeyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_backupdecryptionkey_free(ptr, 1));
var BackupKeysFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_backupkeys_free(ptr, 1));
var BackupSecretsBundleFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_backupsecretsbundle_free(ptr, 1));
var Base64EncodedPkMessageFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_base64encodedpkmessage_free(ptr, 1));
var BaseMigrationDataFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_basemigrationdata_free(ptr, 1));
var BidirectionalCreationResultFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_bidirectionalcreationresult_free(ptr, 1));
var CancelInfoFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_cancelinfo_free(ptr, 1));
var CheckCodeFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_checkcode_free(ptr, 1));
var CollectStrategyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_collectstrategy_free(ptr, 1));
var CrossSigningBootstrapRequestsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_crosssigningbootstraprequests_free(ptr, 1));
var CrossSigningKeyExportFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_crosssigningkeyexport_free(ptr, 1));
var CrossSigningStatusFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_crosssigningstatus_free(ptr, 1));
var Curve25519PublicKeyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_curve25519publickey_free(ptr, 1));
var Curve25519SecretKeyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_curve25519secretkey_free(ptr, 1));
var DecryptedRoomEventFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_decryptedroomevent_free(ptr, 1));
var DecryptedToDeviceEventFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_decryptedtodeviceevent_free(ptr, 1));
var DecryptionSettingsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_decryptionsettings_free(ptr, 1));
var DehydratedDeviceFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_dehydrateddevice_free(ptr, 1));
var DehydratedDeviceKeyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_dehydrateddevicekey_free(ptr, 1));
var DehydratedDevicesFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_dehydrateddevices_free(ptr, 1));
var DeviceFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_device_free(ptr, 1));
var DeviceIdFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_deviceid_free(ptr, 1));
var DeviceKeyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_devicekey_free(ptr, 1));
var DeviceKeyAlgorithmFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_devicekeyalgorithm_free(ptr, 1));
var DeviceKeyIdFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_devicekeyid_free(ptr, 1));
var DeviceListsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_devicelists_free(ptr, 1));
var EciesFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_ecies_free(ptr, 1));
var Ed25519PublicKeyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_ed25519publickey_free(ptr, 1));
var Ed25519SignatureFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_ed25519signature_free(ptr, 1));
var EmojiFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_emoji_free(ptr, 1));
var EncryptedAttachmentFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_encryptedattachment_free(ptr, 1));
var EncryptionInfoFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_encryptioninfo_free(ptr, 1));
var EncryptionSettingsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_encryptionsettings_free(ptr, 1));
var EstablishedEciesFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_establishedecies_free(ptr, 1));
var EstablishedHpkeChannelFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_establishedhpkechannel_free(ptr, 1));
var EventIdFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_eventid_free(ptr, 1));
var HpkeCheckCodeFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_hpkecheckcode_free(ptr, 1));
var HpkeRecipientChannelFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_hpkerecipientchannel_free(ptr, 1));
var HpkeRecipientCreationResultFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_hpkerecipientcreationresult_free(ptr, 1));
var HpkeSenderChannelFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_hpkesenderchannel_free(ptr, 1));
var HpkeSenderCreationResultFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_hpkesendercreationresult_free(ptr, 1));
var IdentityKeysFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_identitykeys_free(ptr, 1));
var InboundCreationResultFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_inboundcreationresult_free(ptr, 1));
var InboundGroupSessionFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_inboundgroupsession_free(ptr, 1));
var InvalidToDeviceEventFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_invalidtodeviceevent_free(ptr, 1));
var KeysBackupRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_keysbackuprequest_free(ptr, 1));
var KeysClaimRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_keysclaimrequest_free(ptr, 1));
var KeysQueryRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_keysqueryrequest_free(ptr, 1));
var KeysUploadRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_keysuploadrequest_free(ptr, 1));
var MaybeSignatureFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_maybesignature_free(ptr, 1));
var MegolmDecryptionErrorFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_megolmdecryptionerror_free(ptr, 1));
var MegolmV1BackupKeyFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_megolmv1backupkey_free(ptr, 1));
var MigrationFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_migration_free(ptr, 1));
var Msc4108IntentDataFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_msc4108intentdata_free(ptr, 1));
var Msc4388IntentDataFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_msc4388intentdata_free(ptr, 1));
var OlmMachineFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_olmmachine_free(ptr, 1));
var OtherUserIdentityFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_otheruseridentity_free(ptr, 1));
var OutboundCreationResultFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_outboundcreationresult_free(ptr, 1));
var OwnUserIdentityFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_ownuseridentity_free(ptr, 1));
var PickledInboundGroupSessionFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_pickledinboundgroupsession_free(ptr, 1));
var PickledSessionFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_pickledsession_free(ptr, 1));
var PkDecryptionFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_pkdecryption_free(ptr, 1));
var PkEncryptionFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_pkencryption_free(ptr, 1));
var PkMessageFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_pkmessage_free(ptr, 1));
var PlainTextToDeviceEventFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_plaintexttodeviceevent_free(ptr, 1));
var PutDehydratedDeviceRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_putdehydrateddevicerequest_free(ptr, 1));
var QrFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_qr_free(ptr, 1));
var QrCodeFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_qrcode_free(ptr, 1));
var QrCodeDataFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_qrcodedata_free(ptr, 1));
var QrCodeIntentDataFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_qrcodeintentdata_free(ptr, 1));
var QrCodeScanFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_qrcodescan_free(ptr, 1));
var RehydratedDeviceFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_rehydrateddevice_free(ptr, 1));
var RoomIdFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roomid_free(ptr, 1));
var RoomKeyCountsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roomkeycounts_free(ptr, 1));
var RoomKeyImportResultFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roomkeyimportresult_free(ptr, 1));
var RoomKeyInfoFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roomkeyinfo_free(ptr, 1));
var RoomKeyWithheldInfoFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roomkeywithheldinfo_free(ptr, 1));
var RoomMessageRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roommessagerequest_free(ptr, 1));
var RoomPendingKeyBundleDetailsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roompendingkeybundledetails_free(ptr, 1));
var RoomSettingsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_roomsettings_free(ptr, 1));
var SasFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_sas_free(ptr, 1));
var SecretsBundleFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_secretsbundle_free(ptr, 1));
var ServerNameFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_servername_free(ptr, 1));
var ShieldStateFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_shieldstate_free(ptr, 1));
var SignatureFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_signature_free(ptr, 1));
var SignatureUploadRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_signatureuploadrequest_free(ptr, 1));
var SignatureVerificationFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_signatureverification_free(ptr, 1));
var SignaturesFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_signatures_free(ptr, 1));
var StoreHandleFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_storehandle_free(ptr, 1));
var StoredRoomKeyBundleDataFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_storedroomkeybundledata_free(ptr, 1));
var ToDeviceEncryptionInfoFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_todeviceencryptioninfo_free(ptr, 1));
var ToDeviceRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_todevicerequest_free(ptr, 1));
var ToDeviceUnableToDecryptInfoFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_todeviceunabletodecryptinfo_free(ptr, 1));
var TracingFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_tracing_free(ptr, 1));
var UTDToDeviceEventFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_utdtodeviceevent_free(ptr, 1));
var UnidirectionalRecipientChannelFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_unidirectionalrecipientchannel_free(ptr, 1));
var UnidirectionalSenderChannelFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_unidirectionalsenderchannel_free(ptr, 1));
var UploadSigningKeysRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_uploadsigningkeysrequest_free(ptr, 1));
var UserDevicesFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_userdevices_free(ptr, 1));
var UserIdFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_userid_free(ptr, 1));
var VerificationRequestFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_verificationrequest_free(ptr, 1));
var VersionsFinalization = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((ptr) => wasm.__wbg_versions_free(ptr, 1));
function addToExternrefTable0(obj) {
  const idx = wasm.__externref_table_alloc();
  wasm.__wbindgen_externrefs.set(idx, obj);
  return idx;
}
function _assertClass(instance, klass) {
  if (!(instance instanceof klass)) {
    throw new Error(`expected instance of ${klass.name}`);
  }
}
var CLOSURE_DTORS = typeof FinalizationRegistry === "undefined" ? { register: () => {
}, unregister: () => {
} } : new FinalizationRegistry((state) => wasm.__wbindgen_destroy_closure(state.a, state.b));
function debugString(val) {
  switch (typeof val) {
    // primitive types
    case "number":
    case "boolean":
    case "undefined":
      return `${val}`;
    case "string":
      return JSON.stringify(val);
    case "bigint":
      return `${val}n`;
    case "symbol":
      return val.description !== void 0 ? `Symbol(${val.description})` : "Symbol";
    case "function":
      return typeof val.name === "string" && val.name !== "" ? `Function(${val.name})` : "Function";
    case "object": {
      if (val === null) {
        return "null";
      }
      if (Array.isArray(val)) {
        return "[" + Array.from(val, debugString).join(", ") + "]";
      }
      if (val instanceof Error) {
        return `${val.name}: ${val.message}
${val.stack}`;
      }
      const toStringOutput = toString.call(val);
      const className = /\[object ([^\]]+)\]/.exec(toStringOutput)?.[1];
      if (className === void 0) {
        return toStringOutput;
      }
      if (className === "Object") {
        try {
          return "Object(" + JSON.stringify(val) + ")";
        } catch (_) {
          return "Object";
        }
      }
      return className;
    }
  }
}
function getArrayJsValueFromWasm0(ptr, len) {
  ptr = ptr >>> 0;
  const mem = getDataViewMemory0();
  const result = [];
  for (let i = ptr; i < ptr + 4 * len; i += 4) {
    result.push(wasm.__wbindgen_externrefs.get(mem.getUint32(i, true)));
  }
  wasm.__externref_drop_slice(ptr, len);
  return result;
}
function getArrayU16FromWasm0(ptr, len) {
  ptr = ptr >>> 0;
  return getUint16ArrayMemory0().subarray(ptr / 2, ptr / 2 + len);
}
function getArrayU8FromWasm0(ptr, len) {
  ptr = ptr >>> 0;
  return getUint8ArrayMemory0().subarray(ptr / 1, ptr / 1 + len);
}
var cachedDataViewMemory0 = null;
function getDataViewMemory0() {
  if (cachedDataViewMemory0 === null || cachedDataViewMemory0.buffer.detached === true || cachedDataViewMemory0.buffer.detached === void 0 && cachedDataViewMemory0.buffer !== wasm.memory.buffer) {
    cachedDataViewMemory0 = new DataView(wasm.memory.buffer);
  }
  return cachedDataViewMemory0;
}
function getStringFromWasm0(ptr, len) {
  ptr = ptr >>> 0;
  return decodeText(getUint8ArrayMemory0().subarray(ptr, ptr + len));
}
var cachedUint16ArrayMemory0 = null;
function getUint16ArrayMemory0() {
  if (cachedUint16ArrayMemory0 === null || cachedUint16ArrayMemory0.byteLength === 0) {
    cachedUint16ArrayMemory0 = new Uint16Array(wasm.memory.buffer);
  }
  return cachedUint16ArrayMemory0;
}
var cachedUint8ArrayMemory0 = null;
function getUint8ArrayMemory0() {
  if (cachedUint8ArrayMemory0 === null || cachedUint8ArrayMemory0.byteLength === 0) {
    cachedUint8ArrayMemory0 = new Uint8Array(wasm.memory.buffer);
  }
  return cachedUint8ArrayMemory0;
}
function handleError(f, args) {
  try {
    return f.apply(this, args);
  } catch (e) {
    const idx = addToExternrefTable0(e);
    wasm.__wbindgen_exn_store(idx);
  }
}
function isLikeNone(x) {
  return x === void 0 || x === null;
}
function makeMutClosure(arg0, arg1, f) {
  const state = { a: arg0, b: arg1, cnt: 1 };
  const real = (...args) => {
    state.cnt++;
    const a = state.a;
    state.a = 0;
    try {
      return f(a, state.b, ...args);
    } finally {
      state.a = a;
      real._wbg_cb_unref();
    }
  };
  real._wbg_cb_unref = () => {
    if (--state.cnt === 0) {
      wasm.__wbindgen_destroy_closure(state.a, state.b);
      state.a = 0;
      CLOSURE_DTORS.unregister(state);
    }
  };
  CLOSURE_DTORS.register(real, state, state);
  return real;
}
function passArray8ToWasm0(arg, malloc) {
  const ptr = malloc(arg.length * 1, 1) >>> 0;
  getUint8ArrayMemory0().set(arg, ptr / 1);
  WASM_VECTOR_LEN = arg.length;
  return ptr;
}
function passArrayJsValueToWasm0(array, malloc) {
  const ptr = malloc(array.length * 4, 4) >>> 0;
  for (let i = 0; i < array.length; i++) {
    const add = addToExternrefTable0(array[i]);
    getDataViewMemory0().setUint32(ptr + 4 * i, add, true);
  }
  WASM_VECTOR_LEN = array.length;
  return ptr;
}
function passStringToWasm0(arg, malloc, realloc) {
  if (realloc === void 0) {
    const buf = cachedTextEncoder.encode(arg);
    const ptr2 = malloc(buf.length, 1) >>> 0;
    getUint8ArrayMemory0().subarray(ptr2, ptr2 + buf.length).set(buf);
    WASM_VECTOR_LEN = buf.length;
    return ptr2;
  }
  let len = arg.length;
  let ptr = malloc(len, 1) >>> 0;
  const mem = getUint8ArrayMemory0();
  let offset = 0;
  for (; offset < len; offset++) {
    const code = arg.charCodeAt(offset);
    if (code > 127) break;
    mem[ptr + offset] = code;
  }
  if (offset !== len) {
    if (offset !== 0) {
      arg = arg.slice(offset);
    }
    ptr = realloc(ptr, len, len = offset + arg.length * 3, 1) >>> 0;
    const view = getUint8ArrayMemory0().subarray(ptr + offset, ptr + len);
    const ret = cachedTextEncoder.encodeInto(arg, view);
    offset += ret.written;
    ptr = realloc(ptr, len, offset, 1) >>> 0;
  }
  WASM_VECTOR_LEN = offset;
  return ptr;
}
function takeFromExternrefTable0(idx) {
  const value = wasm.__wbindgen_externrefs.get(idx);
  wasm.__externref_table_dealloc(idx);
  return value;
}
var cachedTextDecoder = new TextDecoder("utf-8", { ignoreBOM: true });
cachedTextDecoder.decode();
var MAX_SAFARI_DECODE_BYTES = 2146435072;
var numBytesDecoded = 0;
function decodeText(bytes) {
  numBytesDecoded += bytes.length;
  if (numBytesDecoded >= MAX_SAFARI_DECODE_BYTES) {
    cachedTextDecoder = new TextDecoder("utf-8", { ignoreBOM: true });
    cachedTextDecoder.decode();
    numBytesDecoded = bytes.length;
  }
  return cachedTextDecoder.decode(bytes);
}
var cachedTextEncoder = new TextEncoder();
if (!("encodeInto" in cachedTextEncoder)) {
  cachedTextEncoder.encodeInto = function(arg, view) {
    const buf = cachedTextEncoder.encode(arg);
    view.set(buf);
    return {
      read: arg.length,
      written: buf.length
    };
  };
}
var WASM_VECTOR_LEN = 0;
var wasm;
function __wbg_set_wasm(val) {
  wasm = val;
}

// node_modules/@matrix-org/matrix-sdk-crypto-wasm/index.mjs
var defaultURL = new URL("./pkg/matrix_sdk_crypto_wasm_bg.wasm", import.meta.url);
__wbg_set_wasm(
  new Proxy(
    {},
    {
      get() {
        throw new Error(
          "@matrix-org/matrix-sdk-crypto-wasm was used before it was initialized. Call `initAsync` first."
        );
      }
    }
  )
);
var modPromise = null;
async function loadModuleAsync(url) {
  const { instance } = await WebAssembly.instantiateStreaming(fetch(url), {
    // @ts-expect-error: The bindings don't exactly match the 'ExportValue' type
    "./matrix_sdk_crypto_wasm_bg.js": matrix_sdk_crypto_wasm_bg_exports
  });
  __wbg_set_wasm(instance.exports);
  instance.exports.__wbindgen_start();
}
async function initAsync(url = defaultURL) {
  if (!modPromise) modPromise = loadModuleAsync(url);
  await modPromise;
}

// src/crypto-client.ts
var emptyState = () => ({
  pins: {},
  staged: {},
  pending: {},
  rooms: {}
});
var canonical = (value) => {
  if (Array.isArray(value)) return `[${value.map(canonical).join(",")}]`;
  if (value && typeof value === "object")
    return `{${Object.keys(value).sort().map((k) => `${JSON.stringify(k)}:${canonical(value[k])}`).join(",")}}`;
  return JSON.stringify(value);
};
var CryptoBoundaryError = class extends Error {
  constructor(code) {
    super("Encrypted messaging needs attention before continuing.");
    this.code = code;
  }
  code;
};
var CareCryptoClient = class _CareCryptoClient {
  constructor(machine, transport, storage, state, syncScope) {
    this.machine = machine;
    this.transport = transport;
    this.storage = storage;
    this.state = state;
    this.syncScope = syncScope;
  }
  machine;
  transport;
  storage;
  state;
  syncScope;
  static async open(options) {
    if (!options.syntheticEphemeral && (!options.storeName || !options.unlockSecret))
      throw new CryptoBoundaryError("secure_storage_required");
    const stored = await options.storage.load();
    if (options.expectedIdentity && !stored)
      throw new CryptoBoundaryError("crypto_recovery_required");
    await initAsync();
    const machine = await OlmMachine.initialize(
      new UserId(`@${options.actorId.toLowerCase()}:motherwell.local`),
      new DeviceId(options.deviceId),
      options.storeName,
      options.unlockSecret
    );
    machine.roomKeyForwardingEnabled = false;
    machine.roomKeyRequestsEnabled = false;
    const actual = {
      ed25519: machine.identityKeys.ed25519.toBase64(),
      curve25519: machine.identityKeys.curve25519.toBase64()
    };
    for (const expected of [options.expectedIdentity, stored?.ownIdentity])
      if (expected && (expected.ed25519 !== actual.ed25519 || expected.curve25519 !== actual.curve25519)) {
        machine.close();
        throw new CryptoBoundaryError("crypto_recovery_required");
      }
    const state = stored ?? emptyState();
    state.ownIdentity = actual;
    state.requestScopes ??= {};
    state.cancelledRequests ??= [];
    try {
      await options.storage.save(state);
    } catch (error) {
      machine.close();
      throw error;
    }
    return new _CareCryptoClient(
      machine,
      options.transport,
      options.storage,
      state,
      options.syncScope
    );
  }
  get identity() {
    const keys = this.machine.identityKeys;
    return {
      userId: this.machine.userId.toString(),
      deviceId: this.machine.deviceId.toString(),
      identityKeys: {
        curve25519: keys.curve25519.toBase64(),
        ed25519: keys.ed25519.toBase64()
      }
    };
  }
  async staffDeviceProof() {
    const { userId, deviceId, identityKeys: { ed25519, curve25519 } } = this.identity;
    const actor = userId.slice(1, userId.indexOf(":"));
    const statement = ["motherwell/staff-messaging-device/v1", actor, deviceId, ed25519, curve25519].join("\n");
    const signatures = await this.machine.sign(statement);
    try {
      const signature = JSON.parse(signatures.asJSON())[userId]?.[`ed25519:${deviceId}`];
      if (typeof signature !== "string") throw new CryptoBoundaryError("identity_mismatch");
      return { device_id: deviceId, ed25519, curve25519, signature };
    } finally {
      signatures.free();
    }
  }
  close() {
    this.machine.close();
  }
  async requestHash(request) {
    const device = request.type === RequestType.ToDevice ? request : null;
    const input = canonical({
      type: request.type,
      body: JSON.parse(request.body),
      ...device ? { eventType: device.event_type, transaction: device.txn_id } : {}
    });
    const digest = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(input)
    );
    return Array.from(
      new Uint8Array(digest),
      (b) => b.toString(16).padStart(2, "0")
    ).join("");
  }
  async bindRequests(requests, conversation, generation) {
    const scopes = this.state.requestScopes ??= {};
    for (const request of requests) {
      if (!request.id || ![RequestType.KeysClaim, RequestType.ToDevice].includes(request.type))
        throw new CryptoBoundaryError("unsupported_crypto_request");
      const hash = await this.requestHash(request), old = scopes[request.id];
      if (old) {
        if (old.requestHash !== hash)
          throw new CryptoBoundaryError("submission_conflict");
        continue;
      }
      if (Object.keys(scopes).length >= 1e4)
        throw new CryptoBoundaryError("crypto_recovery_required");
      scopes[request.id] = {
        conversation,
        generation,
        kind: request.type === RequestType.ToDevice ? "to_device" : "claim",
        requestHash: hash
      };
    }
    await this.storage.save(this.state);
  }
  async cancelStaleShares(conversation, generation) {
    const cancelled = new Set(this.state.cancelledRequests ?? []);
    for (const [id, scope] of Object.entries(this.state.requestScopes ?? {}))
      if (scope.kind === "to_device" && scope.conversation === conversation && scope.generation !== generation)
        cancelled.add(id);
    this.state.cancelledRequests = [...cancelled].sort();
    await this.storage.save(this.state);
  }
  async flush(_conversation, _generation) {
    for (let iteration = 0; iteration < 8; iteration++) {
      const cancelled = new Set(this.state.cancelledRequests ?? []), requests = (await this.machine.outgoingRequests()).filter(
        (r) => !r.id || !cancelled.has(r.id)
      );
      if (!requests.length) return;
      for (const request of requests) await this.dispatch(request);
    }
    throw new CryptoBoundaryError("key_exchange_incomplete");
  }
  async dispatch(request) {
    if (!request.id)
      throw new CryptoBoundaryError("unsupported_crypto_request");
    if ((this.state.cancelledRequests ?? []).includes(request.id)) return;
    const body = JSON.parse(request.body);
    let response;
    switch (request.type) {
      case RequestType.KeysUpload:
        response = await this.transport.request("POST", "/keys/upload", body);
        break;
      case RequestType.KeysQuery:
        response = await this.transport.request("POST", "/keys/query", {
          request: body
        });
        break;
      case RequestType.KeysClaim:
      case RequestType.ToDevice: {
        const scope = this.state.requestScopes?.[request.id];
        if (!scope || scope.requestHash !== await this.requestHash(request))
          throw new CryptoBoundaryError("crypto_scope_missing");
        if (request.type === RequestType.ToDevice && this.state.rooms[`!${scope.conversation.toLowerCase()}:motherwell.local`] !== scope.generation) {
          await this.cancelStaleShares(
            scope.conversation,
            this.state.rooms[`!${scope.conversation.toLowerCase()}:motherwell.local`] ?? -1
          );
          throw new CryptoBoundaryError("roster_changed");
        }
        await this.storage.save(this.state);
        if (request.type === RequestType.KeysClaim)
          response = await this.transport.request("POST", "/keys/claim", {
            conversation_id: scope.conversation,
            request_id: request.id,
            request: body
          });
        else {
          const packet = request;
          response = await this.transport.request(
            "PUT",
            `/to-device/${encodeURIComponent(packet.event_type)}/${encodeURIComponent(packet.txn_id)}`,
            {
              conversation_id: scope.conversation,
              roster_generation: scope.generation,
              request: body
            }
          );
        }
        break;
      }
      default:
        throw new CryptoBoundaryError("unsupported_crypto_request");
    }
    await this.machine.markRequestAsSent(
      request.id,
      request.type,
      JSON.stringify(response)
    );
  }
  async sync() {
    const since = this.syncScope ? this.state.scopedSyncTokens?.[this.syncScope] : this.state.syncToken;
    const response = await this.transport.request(
      "GET",
      `/sync${since ? `?since=${encodeURIComponent(since)}` : ""}`
    );
    const lists = response.device_lists;
    const events = response.to_device.events;
    await this.machine.receiveSyncChanges(
      JSON.stringify(events),
      new DeviceLists(
        (lists.changed ?? []).map((v) => new UserId(v)),
        (lists.left ?? []).map((v) => new UserId(v))
      ),
      new Map(
        Object.entries(
          response.device_one_time_keys_count
        )
      ),
      new Set(response.device_unused_fallback_key_types),
      new DecryptionSettings(TrustRequirement.Untrusted)
    );
    if (this.syncScope) (this.state.scopedSyncTokens ??= {})[this.syncScope] = response.next_batch;
    else this.state.syncToken = response.next_batch;
    await this.storage.save(this.state);
  }
  async discover(conversation, roster) {
    const users = [
      roster.member_user_id,
      ...roster.staff_user_id ? [roster.staff_user_id] : []
    ];
    await this.machine.updateTrackedUsers(users.map((v) => new UserId(v)));
    await this.flush(conversation, roster.generation);
    if (this.syncScope) {
      await this.dispatch(this.machine.queryKeysForUsers(users.map((v) => new UserId(v))));
      for (const user of users) {
        const known = (await this.machine.getUserDevices(new UserId(user), 0)).devices();
        for (const device of known) {
          const id = device.deviceId.toString();
          const pin = this.state.pins[`${user}|${id}`];
          const bundle = roster.devices.find((entry) => entry.user_id === user && entry.device_id === id);
          if (pin && bundle && !device.isBlacklisted() && !device.isDeleted() && pin.ed25519 === device.ed25519Key?.toBase64() && pin.curve25519 === device.curve25519Key?.toBase64() && pin.ed25519 === bundle.keys[`ed25519:${id}`] && pin.curve25519 === bundle.keys[`curve25519:${id}`]) {
            await device.setLocalTrust(LocalTrust.Verified);
          }
        }
      }
    }
  }
  matchesOwnDevice(bundle) {
    const deviceId = bundle.device_id;
    if (bundle.user_id !== this.machine.userId.toString() || deviceId !== this.machine.deviceId.toString()) return false;
    const { identityKeys } = this.identity;
    if (bundle.keys[`ed25519:${deviceId}`] !== identityKeys.ed25519 || bundle.keys[`curve25519:${deviceId}`] !== identityKeys.curve25519) throw new CryptoBoundaryError("identity_changed");
    return true;
  }
  needsPin(device) {
    const pin = this.state.pins[`${device.user_id}|${device.device_id}`];
    if (!pin) return true;
    if (pin.ed25519 !== device.keys[`ed25519:${device.device_id}`] || pin.curve25519 !== device.keys[`curve25519:${device.device_id}`]) throw new CryptoBoundaryError("identity_changed");
    return false;
  }
  unpinnedMemberDevices(roster) {
    return roster.devices.filter(
      (device) => device.user_id === roster.member_user_id && this.needsPin(device)
    );
  }
  unpinnedDevices(roster) {
    return roster.devices.filter(
      (device) => (device.user_id === roster.member_user_id || device.user_id === roster.staff_user_id) && !this.matchesOwnDevice(device) && this.needsPin(device)
    );
  }
  requireMemberProofScope(roster, proofs) {
    if (roster.staff_user_id !== this.identity.userId || roster.room_id !== `!${proofs.conversation_id}:motherwell.local` || roster.member_user_id !== `@${proofs.member_id}:motherwell.local` || !Number.isSafeInteger(roster.generation) || roster.generation < 1 || roster.generation !== proofs.generation || !Array.isArray(proofs.devices)) throw new CryptoBoundaryError("roster_changed");
  }
  async verifyDeviceProof(device, proofs, current) {
    if (!current()) throw new CryptoBoundaryError("account_changed");
    const matches = proofs.filter((item) => item.device_id === device.device_id);
    const proof = matches[0];
    if (!proof) return;
    if (matches.length > 1 || !proof.ed25519 || !proof.curve25519 || proof.ed25519 !== device.keys[`ed25519:${device.device_id}`] || proof.curve25519 !== device.keys[`curve25519:${device.device_id}`]) throw new CryptoBoundaryError("identity_changed");
    await this.verifyFingerprint(device.user_id, device.device_id, proof.ed25519, proof.curve25519, current);
  }
  /** Independently established proofs for the two accounts in this conversation. */
  async verifyAttestedDevices(roster, proofs, current) {
    this.requireMemberProofScope(roster, proofs);
    if (roster.staff_user_id !== `@${proofs.staff_id}:motherwell.local` || !Array.isArray(proofs.staff_devices)) throw new CryptoBoundaryError("roster_changed");
    for (const device of this.unpinnedDevices(roster)) {
      const accountProofs = device.user_id === roster.staff_user_id ? proofs.staff_devices : proofs.devices;
      await this.verifyDeviceProof(device, accountProofs, current);
    }
  }
  /** Preserve member-only verification for callers using the original proof response. */
  async verifyAttestedMember(roster, proofs, current) {
    this.requireMemberProofScope(roster, proofs);
    for (const device of this.unpinnedMemberDevices(roster)) {
      await this.verifyDeviceProof(device, proofs.devices, current);
    }
  }
  /** Only pass a fingerprint established independently of the relay. */
  async verifyFingerprint(user, deviceId, ed25519, expectedCurve, current = () => true) {
    const device = (await this.machine.getUserDevices(new UserId(user), 0)).get(
      new DeviceId(deviceId)
    );
    if (!device || device.ed25519Key?.toBase64() !== ed25519 || !device.curve25519Key || device.isBlacklisted() || device.isDeleted() || expectedCurve !== void 0 && device.curve25519Key.toBase64() !== expectedCurve)
      throw new CryptoBoundaryError("identity_changed");
    const key = `${user}|${deviceId}`, curve = device.curve25519Key.toBase64(), old = this.state.pins[key];
    if (old && (old.ed25519 !== ed25519 || old.curve25519 !== curve))
      throw new CryptoBoundaryError("identity_changed");
    if (!current()) throw new CryptoBoundaryError("account_changed");
    await device.setLocalTrust(LocalTrust.Verified);
    if (!current()) throw new CryptoBoundaryError("account_changed");
    this.state.pins[key] = { ed25519, curve25519: curve };
    await this.storage.save(this.state);
  }
  trusted(device, user) {
    const pin = this.state.pins[`${user}|${device.deviceId.toString()}`];
    return !!pin && device.isLocallyTrusted() && !device.isBlacklisted() && !device.isDeleted() && pin.ed25519 === device.ed25519Key?.toBase64() && pin.curve25519 === device.curve25519Key?.toBase64();
  }
  async prepare(conversation, roster) {
    if (!roster.staff_user_id)
      throw new CryptoBoundaryError("awaiting_care_device");
    const users = [roster.member_user_id, roster.staff_user_id];
    if (!users.includes(this.identity.userId))
      throw new CryptoBoundaryError("account_changed");
    if (roster.room_id !== `!${conversation.toLowerCase()}:motherwell.local` || !Number.isSafeInteger(roster.generation) || roster.generation < 1)
      throw new CryptoBoundaryError("roster_changed");
    const previous = this.state.rooms[roster.room_id];
    if (previous !== void 0 && previous > roster.generation)
      throw new CryptoBoundaryError("roster_changed");
    if (previous !== void 0 && previous !== roster.generation)
      await this.machine.invalidateGroupSession(new RoomId(roster.room_id));
    await this.cancelStaleShares(conversation, roster.generation);
    this.state.rooms[roster.room_id] = roster.generation;
    await this.storage.save(this.state);
    await this.discover(conversation, roster);
    for (const user of users) {
      const known = (await this.machine.getUserDevices(new UserId(user), 0)).devices();
      const expected = roster.devices.filter((d) => d.user_id === user);
      if (!expected.length) throw new CryptoBoundaryError("unverified_device");
      for (const bundle of expected) {
        if (this.matchesOwnDevice(bundle)) continue;
        const device = known.find(
          (d) => d.deviceId.toString() === bundle.device_id
        );
        if (!device || !this.trusted(device, user))
          throw new CryptoBoundaryError("unverified_device");
        const pin = this.state.pins[`${user}|${bundle.device_id}`];
        if (bundle.keys[`ed25519:${bundle.device_id}`] !== pin.ed25519 || bundle.keys[`curve25519:${bundle.device_id}`] !== pin.curve25519)
          throw new CryptoBoundaryError("identity_changed");
      }
      if (known.some(
        (d) => !d.isBlacklisted() && !d.isDeleted() && !expected.some((e) => e.device_id === d.deviceId.toString())
      ))
        throw new CryptoBoundaryError("unverified_device");
    }
    const missing = await this.machine.getMissingSessions(
      users.map((v) => new UserId(v))
    );
    if (missing) {
      await this.bindRequests([missing], conversation, roster.generation);
      await this.dispatch(missing);
    }
    const settings = new EncryptionSettings();
    settings.algorithm = EncryptionAlgorithm.MegolmV1AesSha2;
    settings.historyVisibility = HistoryVisibility.Joined;
    settings.rotationPeriod = 3600000000n;
    settings.rotationPeriodMessages = 100n;
    settings.sharingStrategy = CollectStrategy.onlyTrustedDevices();
    const shares = await this.machine.shareRoomKey(
      new RoomId(roster.room_id),
      users.map((v) => new UserId(v)),
      settings
    );
    await this.bindRequests(shares, conversation, roster.generation);
    for (const share of shares) await this.dispatch(share);
    this.state.rooms[roster.room_id] = roster.generation;
    await this.storage.save(this.state);
  }
  async encryptAndStage(conversation, roster, submission, content) {
    await this.prepare(conversation, roster);
    const input = canonical({
      conversation,
      room: roster.room_id,
      generation: roster.generation,
      content
    });
    const old = this.state.staged[submission];
    if (old) {
      if (old.input !== input)
        throw new CryptoBoundaryError("submission_conflict");
      await this.storage.save(this.state);
      return structuredClone(old.packet);
    }
    if (this.state.pending[conversation])
      throw new CryptoBoundaryError("pending_message");
    const encrypted = await this.machine.encryptRoomEvent(
      new RoomId(roster.room_id),
      "m.room.message",
      JSON.stringify(content)
    );
    const packet = {
      submission_id: submission,
      roster_generation: roster.generation,
      type: "m.room.encrypted",
      content: JSON.parse(encrypted)
    };
    this.state.staged[submission] = { input, packet, conversation };
    this.state.pending[conversation] = submission;
    await this.storage.save(this.state);
    return structuredClone(packet);
  }
  async acknowledge(submission) {
    const previous = { ...this.state.pending };
    for (const [conversation, id] of Object.entries(this.state.pending))
      if (id === submission) delete this.state.pending[conversation];
    try {
      await this.storage.save(this.state);
    } catch (error) {
      this.state.pending = previous;
      throw error;
    }
  }
  /** Explicitly stop local retries; this cannot unsend a possibly saved packet. */
  async discardPending(submission) {
    await this.acknowledge(submission);
  }
  async pendingPacket(conversation) {
    await this.storage.save(this.state);
    const id = this.state.pending[conversation];
    return id ? structuredClone(this.state.staged[id]?.packet ?? null) : null;
  }
  async decrypt(event) {
    const hash = await crypto.subtle.digest(
      "SHA-256",
      new TextEncoder().encode(canonical(event))
    );
    const digest = Array.from(
      new Uint8Array(hash),
      (b) => b.toString(16).padStart(2, "0")
    ).join("");
    const verified = this.state.verifiedEvents ??= {};
    const prior = verified[event.event_id];
    if (prior) {
      if (prior.digest !== digest)
        throw new CryptoBoundaryError("identity_changed");
      await this.storage.save(this.state);
      return structuredClone(prior.plaintext);
    }
    const result = await this.machine.decryptRoomEvent(
      JSON.stringify(event),
      new RoomId(event.room_id),
      new DecryptionSettings(TrustRequirement.Untrusted)
    );
    const shield = result.shieldState(true), code = shield.code;
    if ((code === void 0 ? shield.color !== ShieldColor.None : ![
      ShieldStateCode.UnsignedDevice,
      ShieldStateCode.UnverifiedIdentity
    ].includes(code)) || result.forwarder !== void 0 || result.forwarderDevice !== void 0 || result.forwardingCurve25519KeyChain.length > 0)
      throw new CryptoBoundaryError("unverified_device");
    const sender = result.sender.toString(), deviceId = result.senderDevice?.toString();
    if (sender !== event.sender || !deviceId)
      throw new CryptoBoundaryError("identity_changed");
    if (sender === this.identity.userId) {
      if (deviceId !== this.identity.deviceId || result.senderCurve25519Key !== this.identity.identityKeys.curve25519 || result.senderClaimedEd25519Key !== this.identity.identityKeys.ed25519)
        throw new CryptoBoundaryError("unverified_device");
    } else {
      const devices = (await this.machine.getUserDevices(new UserId(sender), 0)).devices();
      if (!devices.some(
        (d) => d.deviceId.toString() === deviceId && this.trusted(d, sender) && d.curve25519Key?.toBase64() === result.senderCurve25519Key && d.ed25519Key?.toBase64() === result.senderClaimedEd25519Key
      ))
        throw new CryptoBoundaryError("unverified_device");
    }
    const clear = JSON.parse(result.event);
    if (clear.sender !== event.sender || clear.room_id !== void 0 && clear.room_id !== event.room_id || clear.event_id !== void 0 && clear.event_id !== event.event_id)
      throw new CryptoBoundaryError("identity_changed");
    if (Object.keys(verified).length >= 1e4)
      throw new CryptoBoundaryError("crypto_recovery_required");
    clear.room_id = event.room_id;
    clear.event_id = event.event_id;
    verified[event.event_id] = { digest, plaintext: structuredClone(clear) };
    await this.storage.save(this.state);
    return clear;
  }
};

// src/trusted-browser.ts
async function openVault() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open("motherwell-trusted-staff-browser-v1", 1);
    request.onupgradeneeded = () => request.result.createObjectStore("devices");
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
  });
}
async function wrappingKey(key, id, serverShare) {
  if (!/^[0-9a-f]{64}$/.test(serverShare)) throw new CryptoBoundaryError("storage_unavailable");
  const label = new TextEncoder().encode(`motherwell-staff-v1|${id}|${serverShare}`);
  const bytes = await crypto.subtle.sign("HMAC", key, label);
  try {
    return await crypto.subtle.importKey("raw", bytes, "AES-GCM", false, ["encrypt", "decrypt"]);
  } finally {
    new Uint8Array(bytes).fill(0);
  }
}
async function recalledSecret(id, serverShare) {
  const db = await openVault();
  try {
    const item = await new Promise((resolve, reject) => {
      const request = db.transaction("devices").objectStore("devices").get(id);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
    });
    if (!item) return null;
    const key = await wrappingKey(item.key, id, serverShare);
    const plain = await crypto.subtle.decrypt({ name: "AES-GCM", iv: item.iv }, key, item.ciphertext);
    try {
      return new TextDecoder().decode(plain);
    } finally {
      new Uint8Array(plain).fill(0);
    }
  } catch {
    throw new CryptoBoundaryError("crypto_recovery_required");
  } finally {
    db.close();
  }
}
async function rememberSecret(id, serverShare, secret) {
  const local = await crypto.subtle.generateKey({ name: "HMAC", hash: "SHA-256", length: 256 }, false, ["sign"]);
  const key = await wrappingKey(local, id, serverShare);
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const bytes = new TextEncoder().encode(secret);
  let ciphertext;
  try {
    ciphertext = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, bytes);
  } finally {
    bytes.fill(0);
  }
  const db = await openVault();
  try {
    await new Promise((resolve, reject) => {
      const tx = db.transaction("devices", "readwrite");
      tx.objectStore("devices").put({ key: local, iv, ciphertext }, id);
      tx.oncomplete = () => resolve();
      tx.onabort = tx.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
    });
  } finally {
    db.close();
  }
}

// src/browser-state.ts
var BrowserEncryptedState = class _BrowserEncryptedState {
  constructor(database, key, id) {
    this.database = database;
    this.key = key;
    this.id = id;
  }
  database;
  key;
  id;
  static newUnlockSecret() {
    const bytes = crypto.getRandomValues(new Uint8Array(32));
    return btoa(String.fromCharCode(...bytes));
  }
  static async open(actorId, deviceId, unlockSecret) {
    let raw;
    try {
      raw = Uint8Array.from(atob(unlockSecret), (c) => c.charCodeAt(0));
    } catch {
      throw new CryptoBoundaryError("storage_locked");
    }
    if (raw.length !== 32 || btoa(String.fromCharCode(...raw)) !== unlockSecret) throw new CryptoBoundaryError("storage_locked");
    const id = `${actorId}|${deviceId}`;
    const material = await crypto.subtle.importKey("raw", raw, "HKDF", false, ["deriveKey"]);
    raw.fill(0);
    const key = await crypto.subtle.deriveKey({ name: "HKDF", hash: "SHA-256", salt: new TextEncoder().encode(id), info: new TextEncoder().encode("motherwell-endpoint-app-state-v2") }, material, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
    const database = await new Promise((resolve, reject) => {
      const request = indexedDB.open("motherwell-encrypted-care-client-v2", 1);
      request.onupgradeneeded = () => request.result.createObjectStore("sealed-state");
      request.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
      request.onsuccess = () => resolve(request.result);
    });
    return new _BrowserEncryptedState(database, key, id);
  }
  async load() {
    const sealed = await new Promise((resolve, reject) => {
      const request = this.database.transaction("sealed-state", "readonly").objectStore("sealed-state").get(this.id);
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
    });
    if (!sealed) return null;
    try {
      const clear = await crypto.subtle.decrypt({ name: "AES-GCM", iv: sealed.iv, additionalData: new TextEncoder().encode(this.id) }, this.key, sealed.ciphertext);
      return JSON.parse(new TextDecoder().decode(clear));
    } catch {
      throw new CryptoBoundaryError("storage_locked");
    }
  }
  async save(value) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ciphertext = await crypto.subtle.encrypt({ name: "AES-GCM", iv, additionalData: new TextEncoder().encode(this.id) }, this.key, new TextEncoder().encode(JSON.stringify(value)));
    await new Promise((resolve, reject) => {
      const tx = this.database.transaction("sealed-state", "readwrite");
      tx.objectStore("sealed-state").put({ iv, ciphertext }, this.id);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(new CryptoBoundaryError("storage_unavailable"));
      tx.onabort = () => reject(new CryptoBoundaryError("storage_unavailable"));
    });
  }
};

// src/message-text.ts
function messageTextWithinLimit(value) {
  return typeof value === "string" && Array.from(value).length <= 4e3;
}

// src/member-proof-retry.ts
function nextMemberProofCheck(prior, roster, now) {
  const previous = prior?.roster === roster ? prior : null;
  if (previous && now < previous.retryAt) return null;
  const attempts = Math.min((previous?.attempts ?? 0) + 1, 5);
  const delay = Math.min(6e4, 5e3 * 2 ** (attempts - 1));
  return { roster, attempts, retryAt: now + delay, conflict: previous?.conflict ?? false };
}

// src/dashboard.ts
var PanelError = class extends Error {
  constructor(code) {
    super("Encrypted messaging needs attention.");
    this.code = code;
  }
  code;
};
var target = document.querySelector(".dashboard-message-panel[data-bootstrap-url]");
if (target) void mount(target);
async function mount(panel) {
  const get = (id) => {
    const value = panel.querySelector(`#${id}`);
    if (!value) throw new PanelError("interface_unavailable");
    return value;
  };
  const input = (id) => get(id);
  const button = (id) => get(id);
  const send = button("e2ee-send");
  const draft = get("e2ee-draft");
  const status = get("e2ee-status");
  const messages = get("e2ee-message-list");
  const historyItems = get("chat-history-items");
  const activeConversation = get("care-active-conversation");
  const providerPanel = get("care-team-history"), providerList = get("care-history-providers");
  const moreProviders = button("care-history-more-providers");
  const historyThread = get("care-history-thread"), archiveMessages = get("care-history-messages");
  const historyTitle = get("care-history-provider"), sharedList = get("care-history-list");
  const sharedStatus = get("care-history-status"), older = button("care-history-older");
  let providers = [], providerCursor = null;
  let providerRead = 0, nextProviderCheck = 0;
  let historyProvider = null, before = null, historyRead = 0;
  let activeScroll = null;
  const stored = /* @__PURE__ */ new Set();
  let recording = false;
  let archiveCursor = null, catchingUp = false;
  const historyDate = new Intl.DateTimeFormat(void 0, { year: "numeric", month: "short", day: "numeric" });
  const historyTime = new Intl.DateTimeFormat(void 0, { dateStyle: "medium", timeStyle: "short" });
  function renderHistoryProviders() {
    const listed = providers.filter((provider) => provider.id !== (selected?.assigned_to_id ?? originalActor));
    providerPanel.hidden = !listed.length && !providerCursor;
    moreProviders.hidden = !providerCursor;
    const focusedProvider = document.activeElement instanceof HTMLButtonElement ? document.activeElement.dataset.provider : void 0;
    const fragment = document.createDocumentFragment();
    for (const provider of listed) {
      const item = document.createElement("li"), control = document.createElement("button");
      control.type = "button";
      control.className = "care-history-provider";
      control.dataset.provider = provider.id;
      if (historyProvider?.id === provider.id) control.setAttribute("aria-current", "true");
      const name = document.createElement("span"), date = document.createElement("time");
      name.textContent = provider.name;
      date.dateTime = provider.last_at;
      date.textContent = historyDate.format(new Date(provider.last_at));
      control.append(name, date);
      item.append(control);
      fragment.append(item);
    }
    providerList.replaceChildren(fragment);
    if (focusedProvider) providerList.querySelector(`[data-provider="${CSS.escape(focusedProvider)}"]`)?.focus();
  }
  async function readHistoryProviders(earlier = false) {
    if (earlier ? !providerCursor : Date.now() < nextProviderCheck) return;
    nextProviderCheck = Date.now() + 3e4;
    const version = ++providerRead, expected = epoch;
    const url = new URL(panel.dataset.historyUrl, location.href);
    url.searchParams.set("view", "providers");
    if (earlier && providerCursor) url.searchParams.set("before", providerCursor);
    moreProviders.disabled = true;
    try {
      const data = await json(
        url.href,
        { headers: { "X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Background-Poll": "1" } }
      );
      if (!current(expected) || providerRead !== version) return;
      const merged = new Map((earlier ? providers : []).map((provider) => [provider.id, provider]));
      for (const provider of data.providers) merged.set(provider.id, provider);
      providers = [...merged.values()];
      providerCursor = data.before;
      nextProviderCheck = Number.POSITIVE_INFINITY;
      renderHistoryProviders();
    } catch {
    } finally {
      if (providerRead === version) moreProviders.disabled = false;
    }
  }
  function closeCareHistory(restoreFocus = false) {
    const previous = historyProvider;
    historyProvider = null;
    ++historyRead;
    before = null;
    historyThread.hidden = true;
    activeConversation.hidden = false;
    if (activeScroll) messages.scrollTop = activeScroll.atEnd ? messages.scrollHeight : activeScroll.offset;
    activeScroll = null;
    historyTitle.textContent = "";
    sharedList.replaceChildren();
    sharedStatus.textContent = "";
    older.hidden = true;
    older.disabled = false;
    if (previous) renderHistoryProviders();
    if (restoreFocus && previous) providerList.querySelector(`[data-provider="${CSS.escape(previous.id)}"]`)?.focus();
  }
  async function readCareHistory(earlier = false) {
    const provider = historyProvider;
    if (!provider || earlier && (!before || older.disabled)) return;
    const version = ++historyRead, expected = epoch;
    const url = new URL(panel.dataset.historyUrl, location.href);
    url.searchParams.set("provider", provider.id);
    if (earlier && before) url.searchParams.set("before", before);
    older.disabled = true;
    try {
      const data = await json(
        url.href,
        { headers: { "X-MotherWell-Browser-Binding": originalBinding } }
      );
      if (!current(expected) || historyRead !== version) return;
      const fragment = document.createDocumentFragment();
      for (const entry of [...data.entries].reverse()) {
        const row = document.createElement("article"), body = document.createElement("p"), label = document.createElement("span");
        row.className = entry.member ? "e2ee-message" : "e2ee-message e2ee-message--outgoing";
        body.className = "e2ee-message-text";
        body.textContent = entry.body;
        label.className = "e2ee-message-meta";
        label.textContent = (entry.member ? "Member" : provider.name) + " \xB7 " + historyTime.format(new Date(entry.at));
        row.append(body, label);
        fragment.append(row);
      }
      const oldHeight = archiveMessages.scrollHeight, oldOffset = archiveMessages.scrollTop;
      if (earlier) sharedList.prepend(fragment);
      else sharedList.replaceChildren(fragment);
      before = data.before;
      older.hidden = !before;
      sharedStatus.textContent = sharedList.childElementCount ? "" : "No saved messages yet.";
      archiveMessages.scrollTop = earlier ? oldOffset + archiveMessages.scrollHeight - oldHeight : archiveMessages.scrollHeight;
    } catch {
      if (historyRead === version && current(expected)) sharedStatus.textContent = "History couldn\u2019t load. Select the provider to try again.";
    } finally {
      if (historyRead === version) older.disabled = false;
    }
  }
  providerList.addEventListener("click", (event) => {
    const control = event.target instanceof Element ? event.target.closest("button[data-provider]") : null;
    const provider = providers.find((item) => item.id === control?.dataset.provider);
    if (!provider || provider.id === (selected?.assigned_to_id ?? originalActor)) return;
    if (!historyProvider) activeScroll = { offset: messages.scrollTop, atEnd: messages.scrollHeight - messages.clientHeight - messages.scrollTop < 30 };
    historyProvider = provider;
    historyTitle.textContent = provider.name;
    sharedList.replaceChildren();
    before = null;
    older.hidden = true;
    sharedStatus.textContent = "Opening history\u2026";
    activeConversation.hidden = true;
    historyThread.hidden = false;
    renderHistoryProviders();
    historyTitle.focus();
    void readCareHistory();
    void catchUpHistory();
  });
  button("care-history-back").addEventListener("click", () => closeCareHistory(true));
  moreProviders.addEventListener("click", () => void readHistoryProviders(true));
  older.addEventListener("click", () => void readCareHistory(true));
  async function recordCareHistory(entries, conversation, expected, owner, cursor) {
    for (let i = 0; i < entries.length; i += 4) {
      if (!current(expected, owner, conversation)) return false;
      const batch = entries.slice(i, i + 4);
      try {
        const response = await json(panel.dataset.historyUrl, { method: "POST", headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": input("e2ee-csrf").value,
          "X-MotherWell-Device-ID": owner.identity.deviceId,
          "X-MotherWell-Background-Poll": "1",
          "X-MotherWell-Browser-Binding": originalBinding
        }, body: JSON.stringify({ conversation, entries: batch, cursor }) });
        if (!current(expected, owner, conversation)) return false;
        for (const id of response.saved) stored.add("$" + id);
      } catch {
        return false;
      }
    }
    return true;
  }
  const choices = get("e2ee-conversations");
  const originalActor = panel.dataset.renderActor ?? "";
  const originalBinding = panel.dataset.renderBinding ?? "";
  const originalMember = panel.dataset.memberId ?? "";
  let context = null, descriptor = null;
  let client = null, local = null;
  let selected = null, roster = null;
  let epoch = 0, busy = false, ready = false, pending = null;
  let refreshingDraftFor = null;
  let polling = false;
  let deferredSend = null;
  let typingBusy = false, queuedTyping;
  let lastPulse = 0;
  const typingBubble = get("e2ee-typing");
  const presence = get("chat-presence");
  let lastPresenceAt = 0;
  const mood = get("chat-mood");
  function showPresence(online) {
    lastPresenceAt = online === void 0 ? 0 : Date.now();
    if (presence.hidden === (online === void 0) && presence.dataset.online === String(online === true)) return;
    presence.hidden = online === void 0;
    presence.dataset.online = String(online === true);
    presence.textContent = online === void 0 ? "" : online ? "Online in chat" : "Offline";
  }
  let moodBusy = false;
  async function refreshMood() {
    if (document.hidden || !context || moodBusy || !panel.dataset.moodUrl) return;
    const expected = epoch;
    moodBusy = true;
    try {
      const data = await json(panel.dataset.moodUrl, { headers: {
        "X-MotherWell-Browser-Binding": originalBinding,
        "X-MotherWell-Background-Poll": "1"
      } });
      if (!current(expected)) return;
      mood.hidden = data.state !== "available" || !data.label;
      mood.textContent = mood.hidden ? "" : `Today\u2019s mood: ${data.label} \xB7 Self-reported`;
    } catch {
      if (current(expected)) {
        mood.hidden = true;
        mood.textContent = "";
      }
    } finally {
      moodBusy = false;
    }
  }
  window.setInterval(() => void refreshMood(), 3e4);
  function showTyping(active) {
    if (typingBubble.hidden === !active) return;
    const atEnd = messages.scrollHeight - messages.clientHeight - messages.scrollTop < 30;
    typingBubble.hidden = !active;
    if (active && atEnd) messages.scrollTop = messages.scrollHeight;
  }
  async function syncTyping(active) {
    if (!client || !context || !selected || selected.state !== "staff_active" || selected.assigned_to_id !== originalActor || !descriptor || document.hidden) {
      typingBubble.hidden = true;
      showPresence();
      return;
    }
    if (typingBusy) {
      if (active !== void 0) queuedTyping = active;
      return;
    }
    const conversation = selected.id, expected = epoch, owner = client;
    typingBusy = true;
    try {
      const options = {
        method: active === void 0 ? "GET" : "POST",
        headers: {
          "X-MotherWell-Browser-Binding": originalBinding,
          "X-MotherWell-Device-ID": descriptor.id,
          "X-MotherWell-Background-Poll": "1",
          ...active === void 0 ? {} : { "Content-Type": "application/json", "X-CSRFToken": input("e2ee-csrf").value }
        },
        credentials: "same-origin",
        redirect: "error",
        cache: "no-store",
        signal: AbortSignal.timeout(3500),
        ...active === void 0 ? {} : { body: JSON.stringify({ active }) }
      };
      const response = await fetch(context.relay_base + "conversations/" + conversation + "/typing", options);
      if (!response.ok && response.status !== 401 && response.status !== 403) throw new PanelError("unavailable");
      const peer = response.ok ? await response.json() : null;
      if (current(expected, owner, conversation)) {
        showTyping(peer?.typing === true);
        showPresence(typeof peer?.online === "boolean" ? peer.online : void 0);
      }
    } catch {
      if (current(expected, owner, conversation)) {
        showTyping(false);
        if (Date.now() - lastPresenceAt >= 22e3) showPresence();
      }
    } finally {
      typingBusy = false;
    }
    const next = queuedTyping;
    queuedTyping = void 0;
    if (next !== void 0 && current(expected, owner, conversation)) void syncTyping(next);
  }
  function typingEdit(active) {
    if (active && Date.now() - lastPulse < 2e3 || !active && !lastPulse) return;
    lastPulse = active ? Date.now() : 0;
    void syncTyping(active);
  }
  draft.addEventListener("input", () => typingEdit(!!draft.value.trim()));
  draft.addEventListener("blur", () => typingEdit(false));
  window.setInterval(() => void syncTyping(), 3e3);
  let openingAgain = false;
  let needsRecovery = false;
  let linkedConversation = new URLSearchParams(location.search).get("conversation");
  let proofCheck = null;
  let pendingClaim = null;
  let releaseDeviceLock = null;
  const notice = (text, error = false) => {
    if (status.textContent !== text) status.textContent = text;
    status.classList.toggle("is-error", error);
  };
  const explain = (error) => {
    const code = error instanceof PanelError || error instanceof CryptoBoundaryError ? error.code : "unavailable";
    const repliesUnavailable = "Replies are temporarily unavailable. Contact support if this continues.";
    return {
      authentication_required: "Your staff session changed or expired. Reload and sign in to open messages.",
      access_denied: "Your current assignment does not allow this conversation.",
      unverified_device: repliesUnavailable,
      identity_changed: repliesUnavailable,
      crypto_recovery_required: "Messages couldn\u2019t open in this browser. Contact support.",
      storage_locked: "Messages couldn\u2019t open in this browser. Contact support.",
      storage_unavailable: "Messages are unavailable in this browser. Contact support if this continues.",
      roster_changed: "Refreshing this conversation. Try sending again in a moment.",
      recipient_unavailable: repliesUnavailable,
      device_revoked: "Messages are unavailable in this browser. Contact support.",
      pending_message: "A reply is waiting to send. Use the send arrow to retry or choose Stop retrying.",
      submission_conflict: "The saved reply couldn\u2019t be sent. Contact support if this continues.",
      version_conflict: "This request changed. Refresh the conversation before trying again.",
      rate_limited: "Please wait briefly before trying again.",
      invalid_message: "Enter a message of 4,000 characters or fewer.",
      device_in_use: "Messages are open in another tab. Return to that tab or close it to reply here."
    }[code] ?? (pending ? "Your reply is saved. Use the send arrow to retry." : "This action couldn\u2019t finish. Try again.");
  };
  const current = (expected, owner, conversation) => expected === epoch && !!context && context.actor_id === originalActor && (!owner || client === owner) && (!conversation || selected?.id === conversation);
  const controls = () => {
    const callConversation = context && client && selected?.state === "staff_active" && selected.assigned_to_id === originalActor ? selected.id : "";
    if (panel.dataset.callConversation !== callConversation) panel.dataset.callConversation = callConversation;
    const callDevice = callConversation ? descriptor?.id ?? "" : "";
    if (panel.dataset.callDevice !== callDevice) panel.dataset.callDevice = callDevice;
    const editingDuringRefresh = !!selected && selected.id === refreshingDraftFor;
    send.disabled = !client || !!deferredSend || !editingDuringRefresh && (!ready || busy);
    draft.disabled = !client || !!pending || !editingDuringRefresh && (!ready || busy);
    draft.placeholder = "Write a reply\u2026";
    const sendLabel = pending ? "Retry sending message" : "Send message";
    send.setAttribute("aria-label", sendLabel);
    send.title = sendLabel;
    button("e2ee-stop-retrying").hidden = !pending;
    button("e2ee-stop-retrying").disabled = busy;
    choices.disabled = busy;
    button("e2ee-claim").disabled = busy;
  };
  const lock = (message = "Opening conversation\u2026") => {
    closeCareHistory();
    ++providerRead;
    providers = [];
    providerCursor = null;
    nextProviderCheck = 0;
    providerList.replaceChildren();
    providerPanel.hidden = true;
    stored.clear();
    archiveCursor = null;
    showPresence();
    mood.hidden = true;
    mood.textContent = "";
    ++epoch;
    deferredSend = null;
    typingBubble.hidden = true;
    queuedTyping = void 0;
    lastPulse = 0;
    client?.close();
    client = null;
    local = null;
    releaseDeviceLock?.();
    releaseDeviceLock = null;
    selected = null;
    roster = null;
    ready = false;
    pending = null;
    pendingClaim = null;
    refreshingDraftFor = null;
    proofCheck = null;
    historyItems.replaceChildren();
    draft.value = "";
    button("e2ee-claim").hidden = true;
    choices.replaceChildren();
    choices.hidden = true;
    notice(message);
    controls();
  };
  const transient = (error) => error instanceof PanelError && ["unavailable", "upstream_unavailable", "service_unavailable", "messaging_unavailable", "rate_limited", "network_unavailable", "timeout"].includes(error.code);
  const run = async (work) => {
    if (busy) return;
    busy = true;
    controls();
    const expected = epoch;
    try {
      await work();
    } catch (error) {
      if (expected === epoch && !(polling && transient(error))) notice(explain(error), true);
    } finally {
      busy = false;
      controls();
    }
  };
  const json = async (url, options = {}) => {
    let response;
    try {
      response = await fetch(url, { ...options, credentials: "same-origin", redirect: "error", cache: "no-store", signal: AbortSignal.timeout(1e4) });
    } catch {
      throw new PanelError("unavailable");
    }
    if (response.status === 401 || response.status === 403) {
      lock(response.status === 401 ? "Your staff session changed or expired. Reload to open messages." : "This care conversation is no longer available to your account.");
      context = null;
      controls();
      throw new PanelError(response.status === 401 ? "authentication_required" : "access_denied");
    }
    if (response.status >= 500) throw new PanelError("unavailable");
    if (response.status === 429) throw new PanelError("rate_limited");
    let value;
    try {
      value = await response.json();
    } catch {
      throw new PanelError("unavailable");
    }
    if (!response.ok) throw new PanelError(value && typeof value === "object" && "code" in value ? String(value.code) : "unavailable");
    return value;
  };
  const transport = (expected, device) => ({
    async request(method, path, body) {
      if (!current(expected) || !context) throw new PanelError("authentication_required");
      const owner = context;
      const value = await json(owner.relay_base + path.replace(/^\//, ""), {
        method,
        headers: { "X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Device-ID": device, ...polling ? { "X-MotherWell-Background-Poll": "1" } : {}, ...body ? { "Content-Type": "application/json", "X-CSRFToken": input("e2ee-csrf").value } : {} },
        ...body ? { body: JSON.stringify(body) } : {}
      });
      if (!current(expected) || context !== owner) throw new PanelError("authentication_required");
      return value;
    }
  });
  const descriptorKey = `motherwell-care-device:${originalActor}`;
  const acquireDeviceLock = async (expected) => {
    if (!navigator.locks) throw new PanelError("storage_unavailable");
    return new Promise((resolve, reject) => {
      void navigator.locks.request(`motherwell-care-device:${originalActor}`, { ifAvailable: true }, async (lock2) => {
        if (!lock2 || !current(expected)) {
          reject(new PanelError("device_in_use"));
          return;
        }
        await new Promise((release) => resolve(release));
      }).catch(reject);
    });
  };
  const loadDescriptor = () => {
    const stored2 = localStorage.getItem(descriptorKey);
    if (stored2) {
      let value2;
      try {
        value2 = JSON.parse(stored2);
      } catch {
        throw new CryptoBoundaryError("crypto_recovery_required");
      }
      if (!/^[A-Za-z0-9_-]{1,64}$/.test(value2.id) || value2.identity && (!value2.identity.ed25519 || !value2.identity.curve25519)) throw new CryptoBoundaryError("crypto_recovery_required");
      return value2;
    }
    const value = { id: crypto.randomUUID() };
    localStorage.setItem(descriptorKey, JSON.stringify(value));
    return value;
  };
  async function verifyConversationDevices(owner, expected, conversation, currentRoster) {
    const missing = owner.unpinnedDevices(currentRoster);
    if (!missing.length) {
      proofCheck = null;
      return;
    }
    const scope = JSON.stringify([conversation, currentRoster.generation, missing.map((d) => [d.user_id, d.device_id])]);
    const next = nextMemberProofCheck(proofCheck, scope, Date.now());
    if (!next) {
      if (proofCheck?.conflict) throw new CryptoBoundaryError("identity_changed");
      return;
    }
    proofCheck = next;
    const proofs = await json(panel.dataset.deviceProofUrl ?? "", {
      headers: {
        "X-MotherWell-Browser-Binding": originalBinding,
        "X-MotherWell-Device-ID": owner.identity.deviceId,
        "X-MotherWell-Conversation": conversation,
        ...polling ? { "X-MotherWell-Background-Poll": "1" } : {}
      }
    });
    if (!current(expected, owner, conversation)) return;
    try {
      await owner.verifyAttestedDevices(currentRoster, proofs, () => current(expected, owner, conversation));
    } catch (error) {
      if (proofCheck?.roster === scope && error instanceof CryptoBoundaryError && error.code === "identity_changed") proofCheck.conflict = true;
      throw error;
    }
    if (!owner.unpinnedDevices(currentRoster).length) proofCheck = null;
    else if (proofCheck?.conflict) throw new CryptoBoundaryError("identity_changed");
  }
  async function catchUpHistory() {
    if (catchingUp || !client || !selected || !archiveCursor || !historyProvider) return;
    const owner = client, conversation = selected.id, expected = epoch;
    catchingUp = true;
    try {
      while (historyProvider && archiveCursor && current(expected, owner, conversation)) {
        const cursor = archiveCursor;
        const page = await owner.transport.request("GET", `/conversations/${conversation}/events?limit=100&order=newest&cursor=${encodeURIComponent(cursor)}`);
        if (!current(expected, owner, conversation) || !historyProvider) return;
        const entries = [];
        for (const event of page.results) {
          if (stored.has(event.event_id)) continue;
          try {
            const clear = await owner.decrypt(event);
            if (!current(expected, owner, conversation)) return;
            const content = clear.content;
            if (clear.type === "m.room.message" && content?.msgtype === "m.text" && messageTextWithinLimit(content.body))
              entries.push({ id: event.event_id, body: content.body });
          } catch {
          }
        }
        if (!await recordCareHistory(entries, conversation, expected, owner, cursor)) return;
        archiveCursor = page.next_cursor;
      }
      if (current(expected, owner, conversation)) {
        nextProviderCheck = 0;
        void readHistoryProviders();
      }
    } catch {
    } finally {
      catchingUp = false;
    }
  }
  async function renderHistory(owner, expected, conversation) {
    const page = await owner.transport.request("GET", `/conversations/${conversation}/events?limit=100&order=newest`);
    if (!current(expected, owner, conversation)) return;
    const fragment = document.createDocumentFragment();
    if (archiveCursor === null && page.next_cursor && !stored.has(page.results[page.results.length - 1]?.event_id ?? "")) archiveCursor = page.next_cursor;
    const records = [];
    for (const event of [...page.results].reverse()) {
      const bubble = document.createElement("article");
      bubble.className = `e2ee-message${event.sender === owner.identity.userId ? " e2ee-message--outgoing" : ""}`;
      const text = document.createElement("p");
      text.className = "e2ee-message-text";
      try {
        const clear = await owner.decrypt(event);
        if (!current(expected, owner, conversation)) return;
        const content = clear.content;
        if (clear.type !== "m.room.message" || content?.msgtype !== "m.text" || !messageTextWithinLimit(content.body)) throw new CryptoBoundaryError("unsupported_crypto_request");
        text.textContent = content.body;
        if (!stored.has(event.event_id)) records.push({ id: event.event_id, body: content.body });
      } catch {
        if (!current(expected, owner, conversation)) return;
        text.textContent = "This earlier message is unavailable on this device.";
      }
      const meta = document.createElement("span");
      meta.className = "e2ee-message-meta";
      meta.textContent = `${event.sender === owner.identity.userId ? "You" : "Member"} \xB7 ${new Date(event.origin_server_ts).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
      bubble.append(text, meta);
      fragment.append(bubble);
    }
    if (!page.results.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "No encrypted messages in this conversation yet.";
      fragment.append(empty);
    }
    if (page.next_cursor) {
      const more = document.createElement("p");
      more.className = "muted";
      more.textContent = "Showing the latest page of this conversation.";
      fragment.append(more);
    }
    if (records.length && !recording) {
      recording = true;
      void recordCareHistory(records, conversation, expected, owner).finally(() => {
        recording = false;
      });
    }
    if (!current(expected, owner, conversation)) return;
    const atEnd = messages.scrollHeight - messages.clientHeight - messages.scrollTop < 30;
    const oldOffset = messages.scrollTop;
    const nodes = [...fragment.childNodes];
    if (nodes.length === historyItems.childNodes.length && nodes.every((node, i) => node.isEqualNode(historyItems.childNodes.item(i)))) return;
    historyItems.replaceChildren(fragment);
    messages.scrollTop = atEnd ? messages.scrollHeight : oldOffset;
  }
  async function refreshConversation() {
    if (!client || !selected || !context) return;
    const owner = client, expected = epoch, conversation = selected.id;
    const keepDraft = polling && ready && refreshingDraftFor === conversation;
    if (!keepDraft) {
      ready = false;
      controls();
    }
    const metadata = await owner.transport.request("GET", `/conversations/${conversation}`);
    if (!current(expected, owner, conversation)) return;
    if (metadata.member_id !== originalMember) {
      ready = false;
      refreshingDraftFor = null;
      throw new PanelError("access_denied");
    }
    const previousProvider = selected?.assigned_to_id;
    selected = metadata;
    if (previousProvider !== metadata.assigned_to_id) {
      renderHistoryProviders();
      nextProviderCheck = 0;
      void readHistoryProviders();
    }
    button("e2ee-claim").hidden = metadata.assigned_to_id === originalActor || !["awaiting_staff", "awaiting_assignment"].includes(metadata.state);
    if (metadata.assigned_to_id !== originalActor) {
      ready = false;
      refreshingDraftFor = null;
      showTyping(false);
      showPresence();
      historyItems.replaceChildren();
      notice("Accept this request to reply.");
      return;
    }
    const currentRoster = await owner.transport.request("GET", `/conversations/${conversation}/roster`);
    if (!current(expected, owner, conversation)) return;
    if (currentRoster.member_user_id !== `@${originalMember.toLowerCase()}:motherwell.local`) {
      ready = false;
      refreshingDraftFor = null;
      throw new CryptoBoundaryError("identity_changed");
    }
    if (keepDraft && metadata.state === "staff_active" && roster && JSON.stringify(roster) === JSON.stringify(currentRoster)) {
      await owner.sync();
      if (current(expected, owner, conversation)) await renderHistory(owner, expected, conversation);
      return;
    }
    ready = false;
    refreshingDraftFor = null;
    controls();
    roster = currentRoster;
    await owner.sync();
    if (!current(expected, owner, conversation)) return;
    await owner.discover(conversation, currentRoster);
    if (!current(expected, owner, conversation)) return;
    try {
      await verifyConversationDevices(owner, expected, conversation, currentRoster);
      if (!current(expected, owner, conversation)) return;
      await owner.prepare(conversation, currentRoster);
      if (!current(expected, owner, conversation)) return;
      ready = metadata.state !== "resolved";
      notice(ready ? "" : "This conversation is resolved.");
    } catch (error) {
      if (!current(expected, owner, conversation)) return;
      if (polling && transient(error)) throw error;
      const waitingForProof = error instanceof CryptoBoundaryError && error.code === "unverified_device" && proofCheck && proofCheck.attempts < 3;
      notice(waitingForProof ? "Getting this conversation ready\u2026" : explain(error));
    }
    await owner.sync();
    if (!current(expected, owner, conversation)) return;
    await renderHistory(owner, expected, conversation);
    if (!current(expected, owner, conversation)) return;
    pending = await owner.pendingPacket(conversation);
    controls();
  }
  async function refreshInbox() {
    if (!client || !context) return;
    const owner = client, expected = epoch;
    const page = await owner.transport.request("GET", "/conversations?limit=100");
    if (!current(expected, owner)) return;
    const rows = page.results.filter((row) => row.member_id === originalMember);
    const preferred = linkedConversation ?? selected?.id;
    if (preferred && /^[a-f0-9-]{36}$/.test(preferred) && !rows.some((row) => row.id === preferred)) {
      const linked = await owner.transport.request("GET", `/conversations/${preferred}`);
      if (!current(expected, owner)) return;
      if (linked.member_id !== originalMember) throw new PanelError("access_denied");
      rows.unshift(linked);
    }
    choices.replaceChildren();
    for (const row of rows) {
      const option = document.createElement("option");
      option.value = row.id;
      option.textContent = row.state === "resolved" ? "Resolved conversation" : row.assigned_to_id === originalActor ? "Care conversation" : "Awaiting care response";
      choices.append(option);
    }
    choices.hidden = rows.length < 2;
    const previous = selected;
    selected = rows.find((row) => row.id === linkedConversation) ?? rows.find((row) => row.id === previous?.id) ?? rows.find((row) => row.assigned_to_id === originalActor && row.state !== "resolved") ?? rows[0] ?? null;
    linkedConversation = null;
    if (previous?.id !== selected?.id) {
      closeCareHistory();
      archiveCursor = null;
      showPresence();
      typingBubble.hidden = true;
      draft.value = "";
      pending = null;
      roster = null;
      ready = false;
      proofCheck = null;
      refreshingDraftFor = null;
      historyItems.replaceChildren();
    }
    if (previous?.assigned_to_id !== selected?.assigned_to_id) {
      renderHistoryProviders();
      nextProviderCheck = 0;
    }
    void readHistoryProviders();
    if (!selected) {
      ready = false;
      historyItems.replaceChildren();
      notice("This member has not requested a care conversation yet.");
      controls();
      return;
    }
    choices.value = selected.id;
    await refreshConversation();
  }
  async function openEndpoint() {
    if (!context || !descriptor || document.hidden) return;
    const expected = epoch, identity = descriptor;
    let opened = null;
    let release = null;
    try {
      release = await acquireDeviceLock(expected);
      if (!current(expected)) return;
      const response = await json(panel.dataset.deviceAccessUrl ?? "", {
        headers: { "X-MotherWell-Browser-Binding": originalBinding, "X-MotherWell-Device-ID": identity.id, "X-MotherWell-Background-Poll": "1" }
      });
      if (!current(expected)) return;
      const id = originalActor + "|" + identity.id;
      const saved = await recalledSecret(id, response.access_share);
      if (!current(expected)) return;
      if (!saved && identity.identity) throw new CryptoBoundaryError("crypto_recovery_required");
      const secret = saved ?? BrowserEncryptedState.newUnlockSecret();
      if (!saved) await rememberSecret(id, response.access_share, secret);
      if (!current(expected)) return;
      const storage = await BrowserEncryptedState.open(originalActor, identity.id, secret);
      if (!current(expected)) return;
      if (identity.identity && !await storage.load()) throw new CryptoBoundaryError("crypto_recovery_required");
      const names = await indexedDB.databases?.();
      if (!current(expected)) return;
      if (identity.databases && names && identity.databases.some((name) => !names.some((database) => database.name === name))) throw new CryptoBoundaryError("crypto_recovery_required");
      const before2 = new Set(names?.map((database) => database.name));
      opened = await CareCryptoClient.open({ actorId: originalActor, deviceId: identity.id, storeName: `motherwell-care-crypto-${originalActor}-${identity.id}`, unlockSecret: secret, storage, transport: transport(expected, identity.id), syncScope: originalMember, ...identity.identity ? { expectedIdentity: identity.identity } : {} });
      if (!current(expected)) throw new PanelError("authentication_required");
      const after = await indexedDB.databases?.();
      if (!current(expected)) throw new PanelError("authentication_required");
      descriptor = { ...identity, identity: opened.identity.identityKeys, databases: identity.databases ?? after?.map((database) => database.name).filter((name) => !!name && !before2.has(name)) ?? [] };
      localStorage.setItem(descriptorKey, JSON.stringify(descriptor));
      const remote = await opened.transport.request("GET", "/identity");
      if (!current(expected) || remote.actor_id !== originalActor || remote.actor_role !== "staff") throw new PanelError("access_denied");
      await opened.flush();
      if (!current(expected)) throw new PanelError("authentication_required");
      const proof = await opened.staffDeviceProof();
      if (!current(expected)) throw new PanelError("authentication_required");
      await json(panel.dataset.deviceAccessUrl ?? "", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": input("e2ee-csrf").value,
          "X-MotherWell-Browser-Binding": originalBinding,
          "X-MotherWell-Device-ID": proof.device_id
        },
        body: JSON.stringify(proof)
      });
      if (!current(expected)) throw new PanelError("authentication_required");
      await opened.sync();
      if (!current(expected)) throw new PanelError("authentication_required");
      client = opened;
      opened = null;
      local = storage;
      releaseDeviceLock = release;
      release = null;
      void refreshMood();
      await refreshInbox();
    } catch (error) {
      if (current(expected) && error instanceof CryptoBoundaryError && ["crypto_recovery_required", "storage_locked"].includes(error.code))
        needsRecovery = true;
      throw error;
    } finally {
      opened?.close();
      release?.();
    }
  }
  async function autoOpen() {
    if (document.hidden || !context || client || needsRecovery || openingAgain) return;
    if (busy) return;
    openingAgain = true;
    try {
      await run(() => openEndpoint());
    } finally {
      openingAgain = false;
    }
  }
  choices.addEventListener("change", () => {
    if (!client || !selected) return;
    const id = choices.value;
    closeCareHistory();
    archiveCursor = null;
    draft.value = "";
    ready = false;
    historyItems.replaceChildren();
    selected = { ...selected, id };
    void run(refreshConversation);
  });
  button("e2ee-claim").addEventListener("click", () => void run(async () => {
    if (!client || !selected) return;
    const owner = client, expected = epoch, conversation = selected.id;
    if (!pendingClaim || pendingClaim.conversation !== conversation) pendingClaim = { id: crypto.randomUUID(), conversation, version: selected.version };
    const result = await owner.transport.request("POST", `/conversations/${conversation}/claim`, { submission_id: pendingClaim.id, expected_version: pendingClaim.version });
    if (!current(expected, owner, conversation)) return;
    pendingClaim = null;
    selected = result.conversation;
    await refreshConversation();
  }));
  const composer = get("e2ee-composer");
  draft.addEventListener("keydown", (event) => {
    if (event.key !== "Enter" || event.shiftKey || event.altKey || event.ctrlKey || event.metaKey || event.isComposing || event.keyCode === 229) return;
    event.preventDefault();
    if (!event.repeat && !send.disabled && draft.value.trim()) composer.requestSubmit(send);
  });
  composer.addEventListener("submit", (event) => {
    event.preventDefault();
    if (busy && polling && selected && selected.id === refreshingDraftFor) {
      deferredSend = { epoch, conversation: selected.id, draft: draft.value };
      controls();
      return;
    }
    void run(async () => {
      if (!client || !selected || !roster || !ready) return;
      const owner = client, expected = epoch, conversation = selected.id, generation = roster.generation;
      const previous = await owner.pendingPacket(conversation);
      if (!current(expected, owner, conversation)) return;
      if (!previous && (!draft.value.trim() || !messageTextWithinLimit(draft.value))) throw new PanelError("invalid_message");
      const latest = await owner.transport.request("GET", `/conversations/${conversation}/roster`);
      if (!current(expected, owner, conversation)) return;
      if (latest.generation !== generation) {
        ready = false;
        throw new CryptoBoundaryError("roster_changed");
      }
      const packet = previous ?? await owner.encryptAndStage(conversation, latest, crypto.randomUUID(), { msgtype: "m.text", body: draft.value });
      if (!current(expected, owner, conversation)) return;
      pending = packet;
      draft.value = "";
      typingEdit(false);
      const deliver = () => owner.transport.request("POST", `/conversations/${conversation}/events`, packet);
      try {
        await deliver();
      } catch (error) {
        if (!(error instanceof PanelError) || !["unavailable", "upstream_unavailable", "service_unavailable", "messaging_unavailable"].includes(error.code)) throw error;
        if (!current(expected, owner, conversation)) return;
        await deliver();
      }
      if (!current(expected, owner, conversation)) return;
      await owner.acknowledge(packet.submission_id);
      if (!current(expected, owner, conversation)) return;
      pending = null;
      try {
        await refreshConversation();
      } catch (error) {
        if (!transient(error)) throw error;
      }
    });
  });
  button("e2ee-stop-retrying").addEventListener("click", () => void run(async () => {
    if (!client || !selected) return;
    const owner = client, expected = epoch, conversation = selected.id;
    const packet = await owner.pendingPacket(conversation);
    if (!current(expected, owner, conversation) || !packet) return;
    await owner.discardPending(packet.submission_id);
    if (!current(expected, owner, conversation)) return;
    pending = null;
    notice("Local retries stopped. A packet already accepted by the service cannot be unsent.");
  }));
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      needsRecovery = false;
      lock();
    } else void autoOpen();
  });
  window.addEventListener("pageshow", () => void autoOpen());
  window.addEventListener("pagehide", () => lock());
  window.setInterval(() => {
    if (document.hidden || busy || !context) return;
    if (!client) {
      void autoOpen();
      return;
    }
    refreshingDraftFor = ready && selected ? selected.id : null;
    polling = true;
    void run(refreshInbox).finally(() => {
      polling = false;
      refreshingDraftFor = null;
      const queued = deferredSend;
      deferredSend = null;
      controls();
      if (queued && ready && epoch === queued.epoch && selected?.id === queued.conversation && draft.value === queued.draft)
        composer.requestSubmit();
    });
  }, 5e3);
  controls();
  try {
    if (!/^[a-f0-9]{64}$/.test(originalBinding) || !originalActor || !originalMember) throw new PanelError("authentication_required");
    const metadata = await json(panel.dataset.bootstrapUrl ?? "", { headers: { "X-MotherWell-Browser-Binding": originalBinding } });
    if (metadata.actor_id !== originalActor || metadata.member_id !== originalMember || metadata.browser_binding !== originalBinding || new URL(metadata.relay_base, location.href).origin !== location.origin) throw new PanelError("authentication_required");
    context = metadata;
    descriptor = loadDescriptor();
    await autoOpen();
  } catch (error) {
    notice(explain(error), true);
    controls();
  }
}
