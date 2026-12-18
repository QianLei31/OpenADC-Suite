function test_nonideal()
% 有意义的模型检查：关闭等价、解析极限、噪声强度、DAC 编码。
addpath(fileparts(fileparts(mfilename('fullpath'))));p=ct_params();p.N=4096;p.warmup=512;
n=ni_params();a=simulate_ct(p);b=simulate_nonideal(p,n);assert(isequal(a.code,b.code));
[A,B]=ni_matrices(p,n);[Aref,Bref]=ct_matrices(p);assert(norm(A-Aref)+norm(B-Bref)<1e-14);
n.A0_dB=[60 60 60];n.GBW_Hz=[20e6 10e6 5e6];n.CpOverCi=[.1 .2 .3];
[A,B]=ni_matrices(p,n);[k,g,invA]=ni_stage(p,n);
dc=-A\B;expected=[k(1)/(g(1)*invA(1));0;0];
expected(2)=k(2)*expected(1)/(g(2)*invA(2));expected(3)=k(3)*expected(2)/(g(3)*invA(3));
assert(max(abs(dc(1:3)./expected-1))<1e-10,'Finite-A0 DC transfer wrong.');
n=ni_params();n.inputNoise_nVrtHz=20;z=ni_noise(0,1,p,n,200000);
variance=(20e-9)^2*p.fs/2;assert(abs(var(z)/variance-1)<.02,'Continuous noise PSD normalization wrong.');
n=ni_params();n.dacMismatch=.01;n.DWA=true;r=simulate_nonideal(p,n);
assert(abs(mean(r.weights)-1)<1e-14 && max(abs(r.dac))<=p.Vref+1e-12);
assert(all(ismember(round(r.code/p.unit),-7:2:7)));
fprintf('PASS: ideal bypass, DC gain, CT-noise covariance, DAC levels/normalization.\n');
end
